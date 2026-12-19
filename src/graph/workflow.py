"""Compiled LangGraph RAG workflow shared by the CLI and FastAPI backend."""

from typing import Any, Callable

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph

from src.config.settings import Settings, get_settings
from src.graph.checkpointer import get_checkpointer
from src.graph.nodes import build_nodes
from src.graph.state import BudgetRAGState
from src.retrieval.retriever import retrieve_relevant_docs


def create_groq_models(settings: Settings | None = None) -> tuple[ChatGroq, ChatGroq]:
    """Instantiate primary and fast Groq chat models from settings."""
    cfg = settings or get_settings()
    if not cfg.groq_api_key or cfg.groq_api_key == "your_groq_api_key_here":
        raise RuntimeError(
            "GROQ_API_KEY is missing. Copy .env.example to .env and set your Groq API key."
        )

    llm_main = ChatGroq(
        api_key=cfg.groq_api_key,
        model=cfg.groq_model,
        temperature=0.1,
    )
    llm_fast = ChatGroq(
        api_key=cfg.groq_api_key,
        model=cfg.groq_fast_model,
        temperature=0.0,
    )
    return llm_main, llm_fast


def compile_rag_graph(
    *,
    llm_main: BaseChatModel | None = None,
    llm_fast: BaseChatModel | None = None,
    retriever_fn: Callable = retrieve_relevant_docs,
    checkpointer: Any | None = None,
    settings: Settings | None = None,
):
    """Build and compile the Budget RAG StateGraph with MemorySaver."""
    cfg = settings or get_settings()
    if llm_main is None or llm_fast is None:
        default_main, default_fast = create_groq_models(cfg)
        llm_main = llm_main or default_main
        llm_fast = llm_fast or default_fast

    nodes = build_nodes(
        llm_main=llm_main,
        llm_fast=llm_fast,
        retriever_fn=retriever_fn,
        settings=cfg,
    )

    builder = StateGraph(BudgetRAGState)
    builder.add_node("analyze_and_rewrite", nodes["analyze_and_rewrite"])
    builder.add_node("retrieve", nodes["retrieve"])
    builder.add_node("generate", nodes["generate"])

    builder.add_edge(START, "analyze_and_rewrite")
    builder.add_edge("analyze_and_rewrite", "retrieve")
    builder.add_edge("retrieve", "generate")
    builder.add_edge("generate", END)

    return builder.compile(checkpointer=checkpointer or get_checkpointer())


def run_rag_turn(
    graph,
    *,
    question: str,
    thread_id: str,
    doc_filter: str | None = None,
) -> BudgetRAGState:
    """Execute one user turn in the compiled LangGraph workflow."""
    config = {"configurable": {"thread_id": thread_id}}
    payload: BudgetRAGState = {
        "messages": [HumanMessage(content=question)],
        "user_query": question,
        "manual_doc_filter": doc_filter,
    }
    return graph.invoke(payload, config=config)
