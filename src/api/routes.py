"""FastAPI route definitions reusing the Part A LangGraph workflow."""

import json
import queue
import threading
import uuid

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage

from src.api.schemas import (
    ChatRequest,
    ChatResponse,
    CitationItem,
    HealthResponse,
    SourceDocumentInfo,
    ThreadHistoryResponse,
    ThreadMessageItem,
    TranscriptionResponse,
)
from src.api.speech import (
    AudioValidationError,
    SpeechConfigError,
    transcribe_audio_bytes,
)
from src.config.settings import Settings, get_settings
from src.config.sources import BUDGET_SOURCES, VALID_DOC_TYPES
from src.graph.workflow import compile_rag_graph, run_rag_turn

router = APIRouter(prefix="/api", tags=["budget-rag"])

_NODE_STATUS_LABELS = {
    "analyze_and_rewrite": "Analyzing question & selecting sources...",
    "retrieve": "Searching Union Budget 2026-2027 documents...",
    "generate": "Drafting grounded answer with citations...",
}


def _sse_event(event: str, payload: dict) -> str:
    """Format a Server-Sent Event frame."""
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _resolve_graph(request: Request):
    """Return initialized LangGraph workflow or raise 503 if Groq is unconfigured."""
    graph = getattr(request.app.state, "rag_graph", None)
    if graph is not None:
        return graph

    settings: Settings = getattr(request.app.state, "settings", get_settings())
    try:
        graph = compile_rag_graph(settings=settings)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    request.app.state.rag_graph = graph
    return graph


def _validate_doc_filter(doc_filter: str | None) -> str | None:
    if not doc_filter or doc_filter == "all":
        return None
    if doc_filter not in VALID_DOC_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid doc_filter '{doc_filter}'. Allowed: {', '.join(VALID_DOC_TYPES)}, all",
        )
    return doc_filter


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Report Chroma chunk count and configured Groq/embedding models."""
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    chunk_count = int(getattr(request.app.state, "chroma_chunks", 0))
    groq_ok = bool(
        settings.groq_api_key and settings.groq_api_key != "your_groq_api_key_here"
    )
    return HealthResponse(
        status="ok",
        chroma_chunks=chunk_count,
        groq_model=settings.groq_model,
        groq_fast_model=settings.groq_fast_model,
        groq_whisper_model=settings.groq_whisper_model,
        embedding_model=settings.embedding_model,
        groq_configured=groq_ok,
    )


@router.get("/sources", response_model=list[SourceDocumentInfo])
def list_sources(request: Request) -> list[SourceDocumentInfo]:
    """List the configured Union Budget 2026-2027 PDFs and processed page counts."""
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    items: list[SourceDocumentInfo] = []
    for doc in BUDGET_SOURCES:
        pages_path = settings.processed_dir / f"{doc.filename.rsplit('.', 1)[0]}.pages.json"
        page_count: int | None = None
        if pages_path.exists():
            page_count = len(json.loads(pages_path.read_text(encoding="utf-8")))
        items.append(
            SourceDocumentInfo(
                filename=doc.filename,
                doc_type=doc.doc_type,
                title=doc.title,
                fiscal_year=doc.fiscal_year,
                pages=page_count,
            )
        )
    return items


@router.get("/threads/{thread_id}", response_model=ThreadHistoryResponse)
def get_thread_history(thread_id: str, request: Request) -> ThreadHistoryResponse:
    """Return messages stored in MemorySaver for thread_id."""
    graph = _resolve_graph(request)
    snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
    raw_messages = (
        snapshot.values.get("messages", []) if snapshot and snapshot.values else []
    )
    messages = [
        ThreadMessageItem(
            role="user" if getattr(msg, "type", "") == "human" else "assistant",
            content=str(msg.content),
        )
        for msg in raw_messages
    ]
    return ThreadHistoryResponse(thread_id=thread_id, messages=messages)


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, request: Request) -> ChatResponse:
    """Execute one synchronous RAG turn against the compiled LangGraph workflow."""
    graph = _resolve_graph(request)
    doc_filter = _validate_doc_filter(body.doc_filter)
    thread_id = body.thread_id or f"web-{uuid.uuid4().hex[:8]}"

    result = run_rag_turn(
        graph,
        question=body.message.strip(),
        thread_id=thread_id,
        doc_filter=doc_filter,
    )
    citations = [CitationItem(**item) for item in result.get("citations", [])]
    return ChatResponse(
        thread_id=thread_id,
        answer=result.get("answer", ""),
        standalone_query=result.get("standalone_query", body.message.strip()),
        effective_doc_filter=result.get("effective_doc_filter"),
        citations=citations,
    )


@router.post("/chat/stream")
def chat_stream(body: ChatRequest, request: Request) -> StreamingResponse:
    """Stream node-level progress, citations, and final answer over SSE."""
    graph = _resolve_graph(request)
    doc_filter = _validate_doc_filter(body.doc_filter)
    thread_id = body.thread_id or f"web-{uuid.uuid4().hex[:8]}"
    question = body.message.strip()

    event_queue: queue.Queue[str | None] = queue.Queue()

    def _worker() -> None:
        try:
            event_queue.put(
                _sse_event(
                    "status",
                    {"step": "starting", "message": "Starting Budget RAG workflow...", "thread_id": thread_id},
                )
            )
            config = {"configurable": {"thread_id": thread_id}}
            payload = {
                "messages": [HumanMessage(content=question)],
                "user_query": question,
                "manual_doc_filter": doc_filter,
            }
            final_meta: dict = {
                "thread_id": thread_id,
                "standalone_query": question,
                "effective_doc_filter": doc_filter,
                "citations": [],
                "answer": "",
            }

            for mode, data in graph.stream(
                payload,
                config=config,
                stream_mode=["updates", "messages"],
            ):
                if mode == "messages":
                    chunk, meta = data
                    if meta.get("langgraph_node") == "generate":
                        token = getattr(chunk, "content", "")
                        if token:
                            event_queue.put(_sse_event("token", {"token": str(token)}))
                elif mode == "updates" and isinstance(data, dict):
                    for node_name, node_output in data.items():
                        label = _NODE_STATUS_LABELS.get(node_name, f"Running {node_name}...")
                        event_queue.put(_sse_event("status", {"step": node_name, "message": label}))
                        if not isinstance(node_output, dict):
                            continue
                        if "standalone_query" in node_output:
                            final_meta["standalone_query"] = node_output["standalone_query"]
                        if "effective_doc_filter" in node_output:
                            final_meta["effective_doc_filter"] = node_output["effective_doc_filter"]
                        if "citations" in node_output:
                            final_meta["citations"] = node_output["citations"]
                            event_queue.put(
                                _sse_event("citations", {"citations": node_output["citations"]})
                            )
                        if "answer" in node_output:
                            final_meta["answer"] = node_output["answer"]

            event_queue.put(_sse_event("done", final_meta))
        except Exception as exc:  # noqa: BLE001
            event_queue.put(_sse_event("error", {"detail": str(exc)}))
        finally:
            event_queue.put(None)

    threading.Thread(target=_worker, daemon=True).start()

    def _stream_generator():
        while True:
            item = event_queue.get()
            if item is None:
                break
            yield item

    return StreamingResponse(
        _stream_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio(
    request: Request,
    file: UploadFile = File(...),
) -> TranscriptionResponse:
    """Transcribe browser-recorded audio using Groq Whisper."""
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    groq_client = getattr(request.app.state, "groq_client", None)
    audio_bytes = await file.read()

    try:
        text, model_name = transcribe_audio_bytes(
            audio_bytes,
            filename=file.filename or "recording.webm",
            settings=settings,
            groq_client=groq_client,
        )
    except AudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SpeechConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return TranscriptionResponse(text=text, model=model_name)
