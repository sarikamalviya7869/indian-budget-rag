"""Local persistent Chroma vector store helpers."""

import shutil

from langchain_chroma import Chroma
from langchain_core.documents import Document

from src.config.settings import Settings, get_settings
from src.retrieval.embeddings import get_embeddings


def get_vector_store(settings: Settings | None = None) -> Chroma:
    """Open the persistent local Chroma vector store."""
    cfg = settings or get_settings()
    cfg.chroma_dir.mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name=cfg.chroma_collection_name,
        embedding_function=get_embeddings(cfg.embedding_model),
        persist_directory=str(cfg.chroma_dir),
    )


def rebuild_vector_store(
    documents: list[Document],
    settings: Settings | None = None,
    batch_size: int = 100,
) -> Chroma:
    """Delete any existing Chroma directory and index documents cleanly."""
    cfg = settings or get_settings()
    if cfg.chroma_dir.exists():
        shutil.rmtree(cfg.chroma_dir)
    cfg.chroma_dir.mkdir(parents=True, exist_ok=True)

    store = get_vector_store(cfg)
    for start in range(0, len(documents), batch_size):
        batch = documents[start : start + batch_size]
        store.add_documents(batch)
    return store
