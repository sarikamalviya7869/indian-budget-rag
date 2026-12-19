"""Query-time hybrid retrieval (Vector + BM25 RRF) and citation formatting."""

from functools import lru_cache
import re

from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from src.config.settings import Settings, get_settings
from src.config.sources import VALID_DOC_TYPES
from src.retrieval.vector_store import get_vector_store

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.-][a-z0-9]+)*")


def _tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokenizer preserving section/rate tokens like 115bac or 0.05."""
    return _TOKEN_RE.findall(text.lower())


def _doc_key(doc: Document) -> tuple[str, int, int]:
    meta = doc.metadata
    return (
        str(meta.get("source", "unknown")),
        int(meta.get("page", 0)),
        int(meta.get("chunk_index", 0)),
    )


@lru_cache(maxsize=2)
def _build_bm25_index(
    persist_dir: str,
    collection_name: str,
    expected_count: int,
) -> tuple[BM25Okapi, list[Document]]:
    """Load indexed chunks from Chroma once and build an in-memory BM25 index."""
    store = get_vector_store()
    raw = store.get(include=["documents", "metadatas"])
    texts = raw.get("documents") or []
    metas = raw.get("metadatas") or []
    docs = [
        Document(page_content=text, metadata=meta or {})
        for text, meta in zip(texts, metas)
    ]
    corpus = [_tokenize(d.page_content) for d in docs]
    return BM25Okapi(corpus), docs


def _bm25_search(
    query: str,
    *,
    bm25: BM25Okapi,
    docs: list[Document],
    k: int,
    doc_filter: str | None = None,
) -> list[tuple[Document, float]]:
    """Return top-k positive BM25 matches optionally filtered by doc_type."""
    q_tokens = _tokenize(query)
    if not q_tokens or not docs:
        return []
    scores = bm25.get_scores(q_tokens)
    ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
    hits: list[tuple[Document, float]] = []
    for idx, score in ranked:
        if score <= 0:
            break
        doc = docs[idx]
        if doc_filter and doc.metadata.get("doc_type") != doc_filter:
            continue
        hits.append((doc, float(score)))
        if len(hits) >= k:
            break
    return hits


def _rrf_fuse(
    vector_hits: list[tuple[Document, float]],
    bm25_hits: list[tuple[Document, float]],
    *,
    rrf_k: int = 60,
) -> list[tuple[Document, float]]:
    """Fuse dense vector and BM25 rankings using Reciprocal Rank Fusion."""
    fused_scores: dict[tuple[str, int, int], float] = {}
    doc_by_key: dict[tuple[str, int, int], Document] = {}
    vec_score_by_key: dict[tuple[str, int, int], float] = {}

    for rank, (doc, vscore) in enumerate(vector_hits, start=1):
        key = _doc_key(doc)
        doc_by_key[key] = doc
        vec_score_by_key[key] = float(vscore)
        fused_scores[key] = fused_scores.get(key, 0.0) + 1.0 / (rrf_k + rank)

    for rank, (doc, _) in enumerate(bm25_hits, start=1):
        key = _doc_key(doc)
        doc_by_key.setdefault(key, doc)
        fused_scores[key] = fused_scores.get(key, 0.0) + 1.0 / (rrf_k + rank)

    ordered_keys = sorted(fused_scores, key=lambda k: fused_scores[k], reverse=True)
    return [
        (doc_by_key[key], vec_score_by_key.get(key, 0.50))
        for key in ordered_keys
    ]


def _diversify_results(
    candidates: list[tuple[Document, float]],
    top_k: int,
    max_per_source: int = 3,
) -> list[tuple[Document, float]]:
    """Keep relevance order while preventing one PDF from monopolizing all slots."""
    selected: list[tuple[Document, float]] = []
    overflow: list[tuple[Document, float]] = []
    counts: dict[str, int] = {}

    for item in candidates:
        src = str(item[0].metadata.get("source", "unknown"))
        if counts.get(src, 0) < max_per_source:
            selected.append(item)
            counts[src] = counts.get(src, 0) + 1
            if len(selected) == top_k:
                return selected
        else:
            overflow.append(item)

    for item in overflow:
        if len(selected) >= top_k:
            break
        selected.append(item)
    return selected


def retrieve_relevant_docs(
    query: str,
    *,
    k: int | None = None,
    doc_filter: str | None = None,
    settings: Settings | None = None,
) -> list[tuple[Document, float]]:
    """Hybrid Vector + BM25 RRF retrieval with relevance cutoff and source diversity."""
    cfg = settings or get_settings()
    top_k = k or cfg.top_k
    store = get_vector_store(cfg)
    total_chunks = store._collection.count()  # noqa: SLF001
    if total_chunks == 0:
        return []

    where_filter = (
        {"doc_type": doc_filter}
        if doc_filter and doc_filter in VALID_DOC_TYPES
        else None
    )
    active_filter = doc_filter if where_filter else None

    fetch_k = min(top_k * 3, 18)
    vector_hits = store.similarity_search_with_relevance_scores(
        query,
        k=fetch_k,
        filter=where_filter,
    )

    bm25, bm25_docs = _build_bm25_index(
        str(cfg.chroma_dir),
        cfg.chroma_collection_name,
        total_chunks,
    )
    bm25_hits = _bm25_search(
        query,
        bm25=bm25,
        docs=bm25_docs,
        k=fetch_k,
        doc_filter=active_filter,
    )

    # Fall back to global search if a filtered lookup yields too few chunks
    if where_filter and (len(vector_hits) + len(bm25_hits)) < 2:
        vector_hits = store.similarity_search_with_relevance_scores(query, k=fetch_k)
        bm25_hits = _bm25_search(query, bm25=bm25, docs=bm25_docs, k=fetch_k)
        active_filter = None

    top_vec_score = max((score for _, score in vector_hits), default=0.0)
    if top_vec_score < cfg.min_relevance_score and not bm25_hits:
        return []

    fused = _rrf_fuse(vector_hits, bm25_hits)
    return fused[:top_k] if active_filter else _diversify_results(fused, top_k=top_k)


def format_context_and_citations(
    docs_with_scores: list[tuple[Document, float]],
) -> tuple[str, list[dict]]:
    """Build prompt context text and structured citation dicts."""
    context_blocks: list[str] = []
    citations: list[dict] = []
    seen_keys: set[tuple[str, int, int]] = set()

    for idx, (doc, score) in enumerate(docs_with_scores, start=1):
        meta = doc.metadata
        source = str(meta.get("source", "unknown"))
        page = int(meta.get("page", 0))
        chunk_idx = int(meta.get("chunk_index", 0))
        section = str(meta.get("section", ""))
        title = str(meta.get("title", source))
        doc_type = str(meta.get("doc_type", ""))

        context_blocks.append(
            f"[{idx}] Source: {source} (Page {page}, Section: {section})\n{doc.page_content}"
        )

        key = (source, page, chunk_idx)
        if key not in seen_keys:
            seen_keys.add(key)
            snippet = " ".join(doc.page_content.split())[:220]
            citations.append(
                {
                    "index": idx,
                    "source": source,
                    "title": title,
                    "doc_type": doc_type,
                    "page": page,
                    "section": section,
                    "score": round(float(score), 4),
                    "snippet": snippet,
                }
            )

    return "\n\n---\n\n".join(context_blocks), citations
