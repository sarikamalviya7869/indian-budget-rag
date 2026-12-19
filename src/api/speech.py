"""Groq Whisper speech-to-text transcription helper."""

from typing import Any

from groq import Groq

from src.config.settings import Settings, get_settings

MAX_AUDIO_BYTES = 25 * 1024 * 1024  # 25 MB upload limit
BUDGET_VOCAB_PROMPT = (
    "India Union Budget 2026-2027, Nirmala Sitharaman, lakh crore, fiscal deficit, "
    "capex, FRBM, Income-tax Act 2025, Section 115BAC, Section 202, TDS, TCS, STT, "
    "MAT, Biopharma SHAKTI, ISM 2.0, FAST-DS 2026, customs duty."
)


class AudioValidationError(ValueError):
    """Raised when uploaded audio is empty or exceeds allowed size."""


class SpeechConfigError(RuntimeError):
    """Raised when GROQ_API_KEY is missing for speech transcription."""


def transcribe_audio_bytes(
    audio_bytes: bytes,
    *,
    filename: str = "recording.webm",
    settings: Settings | None = None,
    groq_client: Any | None = None,
) -> tuple[str, str]:
    """Transcribe audio bytes via Groq Whisper and return (text, model_name)."""
    if not audio_bytes:
        raise AudioValidationError("Uploaded audio file is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise AudioValidationError("Audio file exceeds 25 MB limit.")

    cfg = settings or get_settings()
    if groq_client is None:
        if not cfg.groq_api_key or cfg.groq_api_key == "your_groq_api_key_here":
            raise SpeechConfigError(
                "GROQ_API_KEY is missing. Set it in .env to use Groq Whisper."
            )
        groq_client = Groq(api_key=cfg.groq_api_key)

    result = groq_client.audio.transcriptions.create(
        file=(filename, audio_bytes),
        model=cfg.groq_whisper_model,
        language="en",
        prompt=BUDGET_VOCAB_PROMPT,
        response_format="json",
    )
    text = str(getattr(result, "text", "") or "").strip()
    return text, cfg.groq_whisper_model
