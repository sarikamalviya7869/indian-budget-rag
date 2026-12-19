"""End-to-end ingestion CLI: download -> parse -> chunk -> index into ChromaDB."""

import argparse
import time

from src.config.settings import get_settings
from src.ingestion.chunker import build_chunks_from_disk
from src.ingestion.downloader import download_all
from src.ingestion.pdf_parser import parse_all
from src.retrieval.vector_store import rebuild_vector_store


def run_ingestion(
    *,
    skip_download: bool = False,
    skip_parse: bool = False,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> None:
    """Execute the full ingestion and indexing pipeline."""
    cfg = get_settings()
    t0 = time.perf_counter()

    if not skip_download:
        download_all(cfg)

    if not skip_parse:
        parsed = parse_all(cfg)
        for fname, pages in parsed.items():
            print(f"Parsed {fname}: {len(pages)} non-empty pages")

    docs, stats = build_chunks_from_disk(
        cfg,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    for st in stats:
        print(f"Chunked {st.source}: {st.pages} pages -> {st.chunks} chunks")

    print(
        f"Indexing {len(docs)} chunks into ChromaDB using '{cfg.embedding_model}'..."
    )
    store = rebuild_vector_store(docs, cfg)
    count = store._collection.count()  # noqa: SLF001
    elapsed = time.perf_counter() - t0
    print(f"Done in {elapsed:.1f}s. Chroma collection '{cfg.chroma_collection_name}' has {count} chunks.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Union Budget 2026-27 PDFs into ChromaDB.")
    parser.add_argument("--skip-download", action="store_true", help="Use existing raw PDFs.")
    parser.add_argument("--skip-parse", action="store_true", help="Use existing processed Markdown/JSON.")
    parser.add_argument("--chunk-size", type=int, default=None, help="Override CHUNK_SIZE.")
    parser.add_argument("--chunk-overlap", type=int, default=None, help="Override CHUNK_OVERLAP.")
    args = parser.parse_args()

    run_ingestion(
        skip_download=args.skip_download,
        skip_parse=args.skip_parse,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )


if __name__ == "__main__":
    main()
