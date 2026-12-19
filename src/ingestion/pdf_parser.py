"""Layout- and table-aware PDF parser producing per-page Markdown."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re

import pymupdf
import pymupdf4llm

from src.config.settings import Settings, get_settings
from src.config.sources import BUDGET_SOURCES, BudgetDocument
from src.ingestion.cleaners import (
    RUPEE_COMES_FROM_TABLE,
    RUPEE_GOES_TO_TABLE,
    clean_page_markdown,
)

_HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE)
_BOLD_HEADING_RE = re.compile(r"^\*\*([A-Z0-9][^*]{3,90})\*\*\s*$", re.MULTILINE)


@dataclass
class ParsedPage:
    """Normalized page representation with source metadata."""

    source: str
    doc_type: str
    title: str
    fiscal_year: str
    page: int
    section: str
    markdown: str


def _extract_section_hint(markdown: str, current_section: str) -> str:
    """Return the latest heading on the page or fall back to current_section."""
    headings = _HEADING_RE.findall(markdown)
    if headings:
        return headings[-1].replace("*", "").strip()[:120]
    bold_headings = _BOLD_HEADING_RE.findall(markdown)
    if bold_headings:
        return bold_headings[-1].strip()[:120]
    return current_section


def _extract_right_column_english(page: pymupdf.Page) -> str:
    """Extract only the right-side English column on bilingual prose pages."""
    mid = page.rect.width / 2
    clip = pymupdf.Rect(mid, 0, page.rect.width, page.rect.height)
    return page.get_text("text", clip=clip, sort=True)


def _extract_two_column_blocks(page: pymupdf.Page) -> str:
    """Read full-width headers first, then left column, then right column."""
    w = page.rect.width
    blocks = [b for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
    top_full = sorted(
        [b for b in blocks if (b[2] - b[0]) > w * 0.55 and b[1] < 130],
        key=lambda b: b[1],
    )
    rest = [b for b in blocks if b not in top_full]
    left = sorted([b for b in rest if b[0] < w * 0.45], key=lambda b: b[1])
    right = sorted([b for b in rest if b[0] >= w * 0.45], key=lambda b: b[1])
    ordered = top_full + left + right
    return "\n\n".join(b[4].strip() for b in ordered)


def parse_pdf(doc_meta: BudgetDocument, pdf_path: Path) -> list[ParsedPage]:
    """Parse a Budget PDF into cleaned per-page Markdown records."""
    pdf = pymupdf.open(pdf_path)
    total_pages = len(pdf)
    raw_chunks = pymupdf4llm.to_markdown(str(pdf_path), page_chunks=True)

    parsed_pages: list[ParsedPage] = []
    current_section = doc_meta.title

    for idx in range(total_pages):
        page_num = idx + 1
        page = pdf[idx]

        # Handle special layouts per document type
        if doc_meta.filename == "budget_at_a_glance.pdf":
            if page_num in (1, 2, total_pages):
                continue
            if page_num in (3, 4):
                raw_text = _extract_right_column_english(page)
                cleaned = clean_page_markdown(raw_text, is_bilingual=True)
            elif page_num == 6:
                cleaned = RUPEE_COMES_FROM_TABLE
            elif page_num == 7:
                cleaned = RUPEE_GOES_TO_TABLE
            else:
                raw_text = raw_chunks[idx]["text"]
                cleaned = clean_page_markdown(raw_text, is_bilingual=True)
        elif doc_meta.is_two_column:
            if page_num <= 6 and not page.get_text("text").strip():
                continue
            # Pages 9-10 of frbm1.pdf contain wide financial tables; use pymupdf4llm there
            if page.find_tables().tables:
                raw_text = raw_chunks[idx]["text"]
            else:
                raw_text = _extract_two_column_blocks(page)
            cleaned = clean_page_markdown(raw_text, is_bilingual=False)
        else:
            raw_text = raw_chunks[idx]["text"]
            cleaned = clean_page_markdown(raw_text, is_bilingual=doc_meta.is_bilingual)

        if len(cleaned) < 25:
            continue

        current_section = _extract_section_hint(cleaned, current_section)
        parsed_pages.append(
            ParsedPage(
                source=doc_meta.filename,
                doc_type=doc_meta.doc_type,
                title=doc_meta.title,
                fiscal_year=doc_meta.fiscal_year,
                page=page_num,
                section=current_section,
                markdown=cleaned,
            )
        )
    return parsed_pages


def parse_all(settings: Settings | None = None) -> dict[str, list[ParsedPage]]:
    """Parse all configured PDFs and save Markdown + JSON artifacts to processed_dir."""
    cfg = settings or get_settings()
    cfg.processed_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, list[ParsedPage]] = {}

    for doc_meta in BUDGET_SOURCES:
        pdf_path = cfg.raw_dir / doc_meta.filename
        if not pdf_path.exists():
            raise FileNotFoundError(f"Missing raw PDF: {pdf_path}. Run downloader first.")

        pages = parse_pdf(doc_meta, pdf_path)
        stem = pdf_path.stem

        md_out = cfg.processed_dir / f"{stem}.md"
        md_blocks = [f"<!-- Page {p.page} | Section: {p.section} -->\n\n{p.markdown}" for p in pages]
        md_out.write_text("\n\n---\n\n".join(md_blocks), encoding="utf-8")

        json_out = cfg.processed_dir / f"{stem}.pages.json"
        json_out.write_text(
            json.dumps([asdict(p) for p in pages], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        results[doc_meta.filename] = pages

    return results


if __name__ == "__main__":
    parsed = parse_all()
    for fname, pages in parsed.items():
        chars = sum(len(p.markdown) for p in pages)
        print(f"Parsed {fname}: {len(pages)} pages, {chars:,} chars")
