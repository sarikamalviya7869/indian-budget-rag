"""Unit tests for retrieval diversification and citation formatting."""

from langchain_core.documents import Document

from src.retrieval.retriever import (
    _diversify_results,
    _rrf_fuse,
    format_context_and_citations,
)


def test_diversify_results_caps_single_source():
    candidates = [
        (Document(page_content=f"memo {i}", metadata={"source": "memo.pdf", "page": i}), 0.9 - i * 0.01)
        for i in range(5)
    ] + [
        (Document(page_content="speech 1", metadata={"source": "budget_speech.pdf", "page": 24}), 0.80)
    ]

    picked = _diversify_results(candidates, top_k=4, max_per_source=3)
    sources = [d.metadata["source"] for d, _ in picked]
    assert len(picked) == 4
    assert sources.count("memo.pdf") == 3
    assert "budget_speech.pdf" in sources


def test_format_context_and_citations_deduplicates():
    doc = Document(
        page_content="Biopharma SHAKTI outlay of ₹10,000 crore.",
        metadata={
            "source": "budget_speech.pdf",
            "title": "Budget Speech 2026-2027",
            "doc_type": "speech",
            "page": 8,
            "section": "Scaling up manufacturing",
            "chunk_index": 0,
        },
    )
    context, citations = format_context_and_citations([(doc, 0.91234), (doc, 0.91234)])
    assert "[1] Source: budget_speech.pdf (Page 8" in context
    assert len(citations) == 1
    assert citations[0]["score"] == 0.9123


def test_rrf_fuse_boosts_overlapping_hits():
    doc_a = Document(page_content="Section 202 slabs", metadata={"source": "memo.pdf", "page": 7, "chunk_index": 0})
    doc_b = Document(page_content="Fiscal deficit 4.3%", metadata={"source": "frbm1.pdf", "page": 10, "chunk_index": 0})
    fused = _rrf_fuse(
        vector_hits=[(doc_b, 0.85), (doc_a, 0.72)],
        bm25_hits=[(doc_a, 9.4)],
    )
    assert fused[0][0].metadata["source"] == "memo.pdf"
