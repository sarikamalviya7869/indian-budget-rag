"""LangGraph node implementations for query analysis, retrieval, and generation."""

import json
import re
from typing import Callable

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.config.settings import Settings, get_settings
from src.config.sources import VALID_DOC_TYPES
from src.graph.prompts import RAG_ANSWER_SYSTEM_PROMPT, REWRITE_AND_ROUTE_SYSTEM_PROMPT
from src.graph.state import BudgetRAGState
from src.retrieval.retriever import format_context_and_citations, retrieve_relevant_docs

_JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)


def _parse_rewrite_payload(raw_text: str, fallback_query: str) -> tuple[str, str | None]:
    """Parse JSON output from the query analyzer safely."""
    match = _JSON_BLOCK_RE.search(raw_text.strip())
    if not match:
        return fallback_query, None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return fallback_query, None

    standalone = str(data.get("standalone_query") or fallback_query).strip()
    doc_filter = data.get("doc_filter")
    if doc_filter not in VALID_DOC_TYPES:
        doc_filter = None
    return standalone or fallback_query, doc_filter


def build_nodes(
    *,
    llm_main: BaseChatModel,
    llm_fast: BaseChatModel,
    retriever_fn: Callable = retrieve_relevant_docs,
    settings: Settings | None = None,
) -> dict[str, Callable[[BudgetRAGState], dict]]:
    """Create LangGraph node callables with injected LLMs and retriever."""
    cfg = settings or get_settings()

    def analyze_and_rewrite(state: BudgetRAGState) -> dict:
        user_query = state["user_query"].strip()
        manual_filter = state.get("manual_doc_filter")
        history = list(state.get("messages", []))[:-1]  # Prior turns before current HumanMessage

        # Skip extra LLM call on single-turn queries when manual filter is already explicit
        if not history and manual_filter is not None:
            return {
                "standalone_query": user_query,
                "effective_doc_filter": manual_filter if manual_filter in VALID_DOC_TYPES else None,
            }

        recent_history = history[-6:]
        history_text = "\n".join(
            f"{'User' if isinstance(m, HumanMessage) else 'Assistant'}: {m.content}"
            for m in recent_history
        )
        prompt_user = (
            f"Conversation history:\n{history_text}\n\nLatest question: {user_query}"
            if history_text
            else f"Latest question: {user_query}"
        )

        response = llm_fast.invoke(
            [
                SystemMessage(content=REWRITE_AND_ROUTE_SYSTEM_PROMPT),
                HumanMessage(content=prompt_user),
            ]
        )
        standalone, auto_filter = _parse_rewrite_payload(str(response.content), user_query)
        effective_filter = manual_filter if manual_filter in VALID_DOC_TYPES else auto_filter
        return {
            "standalone_query": standalone,
            "effective_doc_filter": effective_filter,
        }

    def retrieve(state: BudgetRAGState) -> dict:
        query = state.get("standalone_query") or state["user_query"]
        doc_filter = state.get("effective_doc_filter")
        docs_with_scores = retriever_fn(
            query,
            k=cfg.top_k,
            doc_filter=doc_filter,
            settings=cfg,
        )
        _, citations = format_context_and_citations(docs_with_scores)
        return {
            "retrieved_docs": [doc for doc, _ in docs_with_scores],
            "citations": citations,
        }

    def generate(state: BudgetRAGState) -> dict:
        docs = state.get("retrieved_docs", [])
        citations = state.get("citations", [])
        docs_with_scores = [
            (doc, citations[idx]["score"] if idx < len(citations) else 0.0)
            for idx, doc in enumerate(docs)
        ]
        context_text, _ = format_context_and_citations(docs_with_scores)
        if not context_text:
            context_text = "No relevant excerpts were retrieved from the indexed documents."

        system_msg = SystemMessage(content=RAG_ANSWER_SYSTEM_PROMPT.format(context=context_text))
        recent_messages = list(state.get("messages", []))[-8:]
        response = llm_main.invoke([system_msg, *recent_messages])
        answer_text = str(response.content).strip()

        return {
            "answer": answer_text,
            "messages": [AIMessage(content=answer_text)],
        }

    return {
        "analyze_and_rewrite": analyze_and_rewrite,
        "retrieve": retrieve,
        "generate": generate,
    }
