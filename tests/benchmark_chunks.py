"""Phase 3 benchmark comparing chunk sizes (500/50 vs 800/100 vs 1000/150) on retrieval recall."""

from dataclasses import dataclass
import shutil
import tempfile
from pathlib import Path

from langchain_chroma import Chroma

from src.config.settings import get_settings
from src.ingestion.chunker import chunk_pages, load_parsed_pages
from src.retrieval.embeddings import get_embeddings
from src.retrieval.retriever import retrieve_relevant_docs
from src.retrieval.vector_store import get_vector_store


@dataclass(frozen=True)
class EvalCase:
    question: str
    expected_source: str
    expected_terms: tuple[str, ...]


EVAL_CASES: tuple[EvalCase, ...] = (
    EvalCase(
        question="What is the outlay for Biopharma SHAKTI and how many NIPER institutes?",
        expected_source="budget_speech.pdf",
        expected_terms=("10,000", "NIPER"),
    ),
    EvalCase(
        question="What is the vertical share of devolution recommended by the 16th Finance Commission?",
        expected_source="budget_speech.pdf",
        expected_terms=("41%", "1.4 lakh crore"),
    ),
    EvalCase(
        question="When does the Income-tax Act, 2025 come into effect?",
        expected_source="budget_speech.pdf",
        expected_terms=("1st April, 2026", "Income-tax Act, 2025"),
    ),
    EvalCase(
        question="What is the STT rate increase on Futures and Options?",
        expected_source="memo.pdf",
        expected_terms=("0.05", "0.15"),
    ),
    EvalCase(
        question="What is the tax holiday for foreign companies using Indian data centres?",
        expected_source="memo.pdf",
        expected_terms=("2047", "data centre"),
    ),
    EvalCase(
        question="What is the TCS rate on overseas tour programme packages?",
        expected_source="memo.pdf",
        expected_terms=("2%", "overseas tour"),
    ),
    EvalCase(
        question="What is the total expenditure and fiscal deficit in BE 2026-27?",
        expected_source="budget_at_a_glance.pdf",
        expected_terms=("53,47,315", "4.3"),
    ),
    EvalCase(
        question="Where does the rupee go to in Budget 2026-27?",
        expected_source="budget_at_a_glance.pdf",
        expected_terms=("States' Share of Taxes", "Interest Payment"),
    ),
    EvalCase(
        question="What is the Central Government debt to GDP target by 2030-31?",
        expected_source="frbm1.pdf",
        expected_terms=("50±1", "55.6"),
    ),
    EvalCase(
        question="What is the allocation for major subsidies in BE 2026-27?",
        expected_source="frbm1.pdf",
        expected_terms=("4.11", "fertiliser"),
    ),
)


def _score_store(store: Chroma, top_k: int = 6) -> tuple[int, int, list[str]]:
    """Run EVAL_CASES against a Chroma store and report misses."""
    source_hits = 0
    term_hits = 0
    misses: list[str] = []
    for case in EVAL_CASES:
        results = store.similarity_search(case.question, k=top_k)
        sources = {d.metadata.get("source") for d in results}
        combined = " ".join(d.page_content for d in results).lower()
        src_ok = case.expected_source in sources
        terms_ok = all(term.lower() in combined for term in case.expected_terms)
        if src_ok:
            source_hits += 1
        if terms_ok:
            term_hits += 1
        if not (src_ok and terms_ok):
            misses.append(
                f"MISS: '{case.question}' | got_sources={sorted(sources)} | src_ok={src_ok}, terms_ok={terms_ok}"
            )
    return source_hits, term_hits, misses


def evaluate_live_index(top_k: int = 6) -> dict:
    """Evaluate retrieval quality against the persisted local chroma_db."""
    cfg = get_settings()
    store = get_vector_store(cfg)
    count = store._collection.count()  # noqa: SLF001

    source_hits = 0
    term_hits = 0
    misses: list[str] = []
    for case in EVAL_CASES:
        docs_with_scores = retrieve_relevant_docs(case.question, k=top_k, settings=cfg)
        results = [d for d, _ in docs_with_scores]
        sources = {d.metadata.get("source") for d in results}
        combined = " ".join(d.page_content for d in results).lower()
        src_ok = case.expected_source in sources
        terms_ok = all(term.lower() in combined for term in case.expected_terms)
        if src_ok:
            source_hits += 1
        if terms_ok:
            term_hits += 1
        if not (src_ok and terms_ok):
            misses.append(
                f"MISS: '{case.question}' | got_sources={sorted(sources)} | src_ok={src_ok}, terms_ok={terms_ok}"
            )

    total = len(EVAL_CASES)
    return {
        "config": f"live ({cfg.chunk_size}/{cfg.chunk_overlap})",
        "chunks": count,
        "source_recall": f"{source_hits}/{total}",
        "term_recall": f"{term_hits}/{total}",
        "misses": misses,
    }


def evaluate_config(chunk_size: int, chunk_overlap: int, top_k: int = 6) -> dict:
    """Index into a temp Chroma dir and measure hit rate across EVAL_CASES."""
    cfg = get_settings()
    pages = load_parsed_pages(cfg.processed_dir)
    docs, _ = chunk_pages(pages, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    embeddings = get_embeddings(cfg.embedding_model)

    tmp_dir = Path(tempfile.mkdtemp(prefix=f"chroma_eval_{chunk_size}_"))
    try:
        store = Chroma(
            collection_name=f"eval_{chunk_size}",
            embedding_function=embeddings,
            persist_directory=str(tmp_dir),
        )
        for i in range(0, len(docs), 100):
            store.add_documents(docs[i : i + 100])

        source_hits, term_hits, misses = _score_store(store, top_k=top_k)
        total = len(EVAL_CASES)
        return {
            "config": f"{chunk_size}/{chunk_overlap}",
            "chunks": len(docs),
            "source_recall": f"{source_hits}/{total}",
            "term_recall": f"{term_hits}/{total}",
            "misses": misses,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Benchmark Budget RAG retrieval.")
    parser.add_argument("--compare", action="store_true", help="Rebuild and compare 500/50, 800/100, 1000/150.")
    args = parser.parse_args()

    if args.compare:
        for size, overlap in [(500, 50), (800, 100), (1000, 150)]:
            print(evaluate_config(size, overlap))
    else:
        print(evaluate_live_index())
