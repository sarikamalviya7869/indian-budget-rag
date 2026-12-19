"""Local HuggingFace embedding model loader."""

from functools import lru_cache

from langchain_huggingface import HuggingFaceEmbeddings

from src.config.settings import get_settings


@lru_cache(maxsize=2)
def get_embeddings(model_name: str | None = None) -> HuggingFaceEmbeddings:
    """Return a cached local HuggingFaceEmbeddings instance."""
    name = model_name or get_settings().embedding_model
    return HuggingFaceEmbeddings(
        model_name=name,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
