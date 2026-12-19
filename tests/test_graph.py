"""Unit tests for the LangGraph RAG workflow and MemorySaver state."""

from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from src.graph.workflow import compile_rag_graph, run_rag_turn


def test_langgraph_workflow_multi_turn_memory():
    fake_fast = FakeListChatModel(
        responses=[
            '{"standalone_query": "What is the STT rate increase on Futures?", "doc_filter": "tax_memo"}',
            '{"standalone_query": "When does the STT rate increase take effect?", "doc_filter": "tax_memo"}',
        ]
    )
    fake_main = FakeListChatModel(
        responses=[
            "STT on Futures is raised from 0.02% to 0.05% [memo.pdf, p. 48].",
            "The revised STT rates take effect from 1st April, 2026 [memo.pdf, p. 66].",
        ]
    )

    def fake_retriever(query: str, *, k: int = 6, doc_filter=None, settings=None):
        doc = Document(
            page_content="STT on sale of a future is raised from 0.02% to 0.05% from 1st April, 2026.",
            metadata={
                "source": "memo.pdf",
                "doc_type": "tax_memo",
                "title": "Finance Bill Memorandum",
                "page": 66,
                "section": "STT rate increase",
                "chunk_index": 0,
            },
        )
        return [(doc, 0.91)]

    graph = compile_rag_graph(
        llm_main=fake_main,
        llm_fast=fake_fast,
        retriever_fn=fake_retriever,
    )

    turn1 = run_rag_turn(graph, question="What is the STT change?", thread_id="t1")
    assert "0.05%" in turn1["answer"]
    assert turn1["citations"][0]["source"] == "memo.pdf"

    turn2 = run_rag_turn(graph, question="When does it apply?", thread_id="t1")
    assert "1st April, 2026" in turn2["answer"]

    state = graph.get_state({"configurable": {"thread_id": "t1"}})
    assert len(state.values["messages"]) == 4  # 2 Human + 2 AI messages persisted
