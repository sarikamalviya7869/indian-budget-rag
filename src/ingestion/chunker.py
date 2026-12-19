"""Section- and metadata-preserving chunker using LangChain RecursiveCharacterTextSplitter."""

from dataclasses import dataclass
import json
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.config.settings import Settings, get_settings
from src.ingestion.pdf_parser import ParsedPage


@dataclass
class ChunkStats:
    """Summary counts for a chunked document."""

    source: str
    pages: int
    chunks: int


def load_parsed_pages(processed_dir: Path) -> list[ParsedPage]:
    """Load all *.pages.json files from processed_dir."""
    pages: list[ParsedPage] = []
    for json_path in sorted(processed_dir.glob("*.pages.json")):
        raw_items = json.loads(json_path.read_text(encoding="utf-8"))
        for item in raw_items:
            pages.append(ParsedPage(**item))
    return pages


def chunk_pages(
    pages: list[ParsedPage],
    *,
    chunk_size: int,
    chunk_overlap: int,
) -> tuple[list[Document], list[ChunkStats]]:
    """Split ParsedPage records into LangChain Documents with rich metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " ", ""],
        length_function=len,
    )

    documents: list[Document] = []
    counts_by_source: dict[str, list[int]] = {}  # [page_count, chunk_count]

    for page in pages:
        counts_by_source.setdefault(page.source, [0, 0])
        counts_by_source[page.source][0] += 1

        base_meta = {
            "source": page.source,
            "doc_type": page.doc_type,
            "title": page.title,
            "fiscal_year": page.fiscal_year,
            "page": page.page,
            "section": page.section,
        }
        split_docs = splitter.create_documents(
            texts=[page.markdown],
            metadatas=[base_meta],
        )
        for idx, doc in enumerate(split_docs):
            doc.metadata["chunk_index"] = idx
            documents.append(doc)
        counts_by_source[page.source][1] += len(split_docs)

    stats = [
        ChunkStats(source=src, pages=vals[0], chunks=vals[1])
        for src, vals in counts_by_source.items()
    ]
    return documents, stats


def build_chunks_from_disk(
    settings: Settings | None = None,
    *,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> tuple[list[Document], list[ChunkStats]]:
    """Load parsed pages from disk and return chunked LangChain Documents."""
    cfg = settings or get_settings()
    pages = load_parsed_pages(cfg.processed_dir)
    if not pages:
        raise FileNotFoundError(
            f"No *.pages.json files found in {cfg.processed_dir}. Run pdf_parser first."
        )
    return chunk_pages(
        pages,
        chunk_size=chunk_size or cfg.chunk_size,
        chunk_overlap=chunk_overlap if chunk_overlap is not None else cfg.chunk_overlap,
    )
