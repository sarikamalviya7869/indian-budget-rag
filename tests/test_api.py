"""Unit tests for the Part B FastAPI endpoints and SSE streaming."""

from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from src.api.app import create_app
from src.graph.workflow import compile_rag_graph


def _build_test_client() -> TestClient:
    fake_fast = FakeListChatModel(
        responses=[
            '{"standalone_query": "What is the fiscal deficit in BE 2026-27?", "doc_filter": "budget_glance"}',
            '{"standalone_query": "What is the total expenditure in BE 2026-27?", "doc_filter": "budget_glance"}',
        ]
    )
    fake_main = FakeListChatModel(
        responses=[
            "Fiscal deficit in BE 2026-27 is 4.3% of GDP [budget_at_a_glance.pdf, p. 5].",
            "Total expenditure in BE 2026-27 is ₹53,47,315 crore [budget_at_a_glance.pdf, p. 5].",
        ]
    )

    def fake_retriever(query: str, *, k: int = 6, doc_filter=None, settings=None):
        doc = Document(
            page_content="Total expenditure BE 2026-27 is ₹53,47,315 crore; Fiscal Deficit is 4.3% of GDP.",
            metadata={
                "source": "budget_at_a_glance.pdf",
                "doc_type": "budget_glance",
                "title": "Budget at a Glance 2026-2027",
                "page": 5,
                "section": "Budget at a Glance",
                "chunk_index": 0,
            },
        )
        return [(doc, 0.94)]

    graph = compile_rag_graph(
        llm_main=fake_main,
        llm_fast=fake_fast,
        retriever_fn=fake_retriever,
    )
    app = create_app(custom_graph=graph, skip_warmup=True)
    return TestClient(app)


def test_health_and_sources():
    with _build_test_client() as client:
        health_resp = client.get("/api/health")
        assert health_resp.status_code == 200
        assert health_resp.json()["status"] == "ok"

        sources_resp = client.get("/api/sources")
        assert sources_resp.status_code == 200
        filenames = {item["filename"] for item in sources_resp.json()}
        assert {"budget_speech.pdf", "memo.pdf", "budget_at_a_glance.pdf", "frbm1.pdf"} <= filenames


def test_chat_history_and_stream():
    with _build_test_client() as client:
        chat_resp = client.post(
            "/api/chat",
            json={"message": "What is the fiscal deficit?", "thread_id": "web-1"},
        )
        assert chat_resp.status_code == 200
        data = chat_resp.json()
        assert data["thread_id"] == "web-1"
        assert "4.3%" in data["answer"]
        assert data["citations"][0]["source"] == "budget_at_a_glance.pdf"

        bad_resp = client.post(
            "/api/chat",
            json={"message": "Hello", "doc_filter": "unknown_doc"},
        )
        assert bad_resp.status_code == 400

        with client.stream(
            "POST",
            "/api/chat/stream",
            json={"message": "And total expenditure?", "thread_id": "web-1"},
        ) as stream_resp:
            assert stream_resp.status_code == 200
            body = "".join(stream_resp.iter_text())
            assert "event: status" in body
            assert "event: citations" in body
            assert "event: token" in body
            assert "event: done" in body
            assert "53,47,315" in body

        hist_resp = client.get("/api/threads/web-1")
        assert hist_resp.status_code == 200
        assert len(hist_resp.json()["messages"]) == 4


class _FakeTranscriptions:
    def create(self, **kwargs):
        class _Result:
            text = "What is the fiscal deficit in BE 2026-27?"

        return _Result()


class _FakeAudio:
    transcriptions = _FakeTranscriptions()


class _FakeGroqClient:
    audio = _FakeAudio()


def test_transcribe_endpoint():
    with _build_test_client() as client:
        client.app.state.groq_client = _FakeGroqClient()

        resp = client.post(
            "/api/transcribe",
            files={"file": ("voice.webm", b"fake-webm-bytes", "audio/webm")},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["text"] == "What is the fiscal deficit in BE 2026-27?"
        assert body["model"] == "whisper-large-v3-turbo"

        empty_resp = client.post(
            "/api/transcribe",
            files={"file": ("empty.webm", b"", "audio/webm")},
        )
        assert empty_resp.status_code == 400
