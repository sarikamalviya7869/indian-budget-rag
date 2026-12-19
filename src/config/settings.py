"""Application configuration loaded from environment variables and .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed runtime settings for ingestion, retrieval, and generation."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_fast_model: str = "openai/gpt-oss-20b"
    groq_whisper_model: str = "whisper-large-v3-turbo"

    embedding_model: str = "BAAI/bge-base-en-v1.5"

    chunk_size: int = 800
    chunk_overlap: int = 100
    top_k: int = 6
    min_relevance_score: float = 0.25

    raw_data_dir: Path = Path("data/raw")
    processed_data_dir: Path = Path("data/processed")
    chroma_persist_dir: Path = Path("chroma_db")
    chroma_collection_name: str = "india_budget_2026_27"

    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def resolve_path(self, path: Path) -> Path:
        """Resolve a configured path relative to the project root."""
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def raw_dir(self) -> Path:
        return self.resolve_path(self.raw_data_dir)

    @property
    def processed_dir(self) -> Path:
        return self.resolve_path(self.processed_data_dir)

    @property
    def chroma_dir(self) -> Path:
        return self.resolve_path(self.chroma_persist_dir)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
