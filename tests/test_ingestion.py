"""Unit tests for ingestion cleaners and recursive chunking."""

from src.ingestion.chunker import chunk_pages
from src.ingestion.cleaners import clean_page_markdown
from src.ingestion.pdf_parser import ParsedPage


def test_clean_page_markdown_strips_bilingual_and_empty_cells():
    raw = """<!-- Start of picture text -->
5
| 1. राजस्व प्रावियां | 1. Revenue Receipts | 3036619 | 3533150 |
|---|---|---|---|
| 2. कर राजस्व<br>केंद्र को | 2. Tax Revenue<br>(Net to Centre) | 2500039 | 2866922 |
<!-- End of picture text -->"""

    cleaned = clean_page_markdown(raw, is_bilingual=True)
    assert "राजस्व" not in cleaned
    assert "picture text" not in cleaned
    assert "| 1. Revenue Receipts | 3036619 | 3533150 |" in cleaned
    assert "2. Tax Revenue (Net to Centre)" in cleaned


def test_chunk_pages_preserves_metadata():
    pages = [
        ParsedPage(
            source="memo.pdf",
            doc_type="tax_memo",
            title="Memorandum",
            fiscal_year="2026-27",
            page=48,
            section="STT rate increase",
            markdown="It is proposed to raise the STT on Futures to 0.05%. " * 25,
        )
    ]
    docs, stats = chunk_pages(pages, chunk_size=500, chunk_overlap=50)
    assert len(docs) >= 2
    assert stats[0].source == "memo.pdf"
    assert stats[0].chunks == len(docs)
    for idx, doc in enumerate(docs):
        assert doc.metadata["page"] == 48
        assert doc.metadata["doc_type"] == "tax_memo"
        assert doc.metadata["chunk_index"] == idx
        assert len(doc.page_content) <= 500
