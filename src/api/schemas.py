"""Pydantic request and response schemas for the Budget RAG FastAPI backend."""

from pydantic import BaseModel, Field


class CitationItem(BaseModel):
    """Single source citation returned alongside an assistant answer."""

    index: int
    source: str
    title: str
    doc_type: str
    page: int
    section: str
    score: float
    snippet: str


class ChatRequest(BaseModel):
    """User chat turn payload."""

    message: str = Field(..., min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, max_length=120)
    doc_filter: str | None = Field(default=None, max_length=40)


class ChatResponse(BaseModel):
    """Structured answer with rewritten query and citations."""

    thread_id: str
    answer: str
    standalone_query: str
    effective_doc_filter: str | None = None
    citations: list[CitationItem] = Field(default_factory=list)


class SourceDocumentInfo(BaseModel):
    """Indexed Union Budget PDF metadata."""

    filename: str
    doc_type: str
    title: str
    fiscal_year: str
    pages: int | None = None


class HealthResponse(BaseModel):
    """Backend health and model status."""

    status: str
    chroma_chunks: int
    groq_model: str
    groq_fast_model: str
    groq_whisper_model: str
    embedding_model: str
    groq_configured: bool


class TranscriptionResponse(BaseModel):
    """Speech-to-text transcription returned by Groq Whisper."""

    text: str
    model: str


class ThreadMessageItem(BaseModel):
    """Single turn stored in MemorySaver."""

    role: str
    content: str


class ThreadHistoryResponse(BaseModel):
    """Persisted conversation history for a thread_id."""

    thread_id: str
    messages: list[ThreadMessageItem] = Field(default_factory=list)
