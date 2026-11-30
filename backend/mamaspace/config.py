"""Central settings, read once from environment variables.

Nothing secret is ever hard-coded here: every key comes from the
environment (a local `.env` file in development, Render's dashboard in production).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

try:  # optional in production
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


def _normalise_db_url(url: str | None) -> str | None:
    """psycopg (v3) wants plain `postgresql://`; LangChain-era URLs used `postgresql+psycopg2://`."""
    if not url:
        return url
    for prefix in ("postgresql+psycopg2://", "postgresql+psycopg://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql://" + url[len(prefix):]
    return url


@dataclass(frozen=True)
class Settings:
    database_url: str | None = field(default_factory=lambda: _normalise_db_url(os.getenv("DATABASE_URL")))
    groq_api_key: str | None = field(default_factory=lambda: os.getenv("GROQ_API_KEY"))

    # Groq retired llama-3.3-70b-versatile on 2026-08-16. These are Groq's recommended
    # replacements; override with env vars when Groq changes its catalogue again.
    chat_model: str = field(default_factory=lambda: os.getenv("CHAT_MODEL", "openai/gpt-oss-120b"))
    fast_model: str = field(default_factory=lambda: os.getenv("FAST_MODEL", "openai/gpt-oss-20b"))
    whisper_model: str = field(default_factory=lambda: os.getenv("WHISPER_MODEL", "whisper-large-v3"))

    # Must match the model used by ingest.py, otherwise retrieval returns noise.
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    collection_name: str = field(default_factory=lambda: os.getenv("COLLECTION_NAME", "mamaspace_docs"))

    telegram_token: str | None = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN"))
    # Public https URL of this backend, e.g. https://mamaspace-api.onrender.com
    # Render sets RENDER_EXTERNAL_URL automatically, so you rarely need PUBLIC_URL.
    public_url: str | None = field(
        default_factory=lambda: (os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/") or None
    )
    telegram_webhook_secret: str = field(default_factory=lambda: os.getenv("TELEGRAM_WEBHOOK_SECRET", ""))

    # Comma-separated list of front-end origins allowed to call the API.
    allowed_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
            if o.strip()
        ]
    )

    memory_turns: int = int(os.getenv("MEMORY_TURNS", "6"))  # messages of context sent to the LLM
    # Telegram only: minutes the last few messages are held in RAM (never saved). 0 = off.
    memory_minutes: int = int(os.getenv("MEMORY_MINUTES", "30"))
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "12"))


settings = Settings()
