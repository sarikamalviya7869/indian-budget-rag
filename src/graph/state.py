"""LangGraph state definition for the Budget 2026-2027 RAG workflow."""

from typing import Annotated, TypedDict

from langchain_core.documents import Document
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class BudgetRAGState(TypedDict, total=False):
    """Conversation and retrieval state persisted across turns via MemorySaver."""

    messages: Annotated[list[AnyMessage], add_messages]
    user_query: str
    standalone_query: str
    manual_doc_filter: str | None
    effective_doc_filter: str | None
    retrieved_docs: list[Document]
    citations: list[dict]
    answer: str
