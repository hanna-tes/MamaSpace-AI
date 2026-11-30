"""The one chat pipeline used by both the web app and Telegram.

  1. keyword safety check        (deterministic, no LLM)
  2. LLM triage                  (second safety net + English search query)
  3. retrieve trusted guidelines (pgvector)
  4. generate answer using recent context (Groq)

Context comes from the mother's own device (web) or short-lived RAM (Telegram).
Nothing about her is saved, and message text is never logged.
"""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field

from . import llm, memory, rag
from .config import settings
from .safety import check_safety, crisis_response, detect_lang

log = logging.getLogger(__name__)

ERROR_MESSAGES = {
    "en": "⚠️ I'm having trouble connecting right now. Please try again in a moment. 💕",
    "am": "⚠️ ይቅርታ፣ አሁን ላይ መገናኘት አልቻልኩም። እባክሽ ጥቂት ቆይተሽ እንደገና ሞክሪ። 💕",
    "fr": "⚠️ J'ai du mal à me connecter pour le moment. Réessayez dans un instant. 💕",
}
SLOW_DOWN_MESSAGES = {
    "en": "🌸 You're sending messages very quickly. Please wait a minute and try again.",
    "am": "🌸 መልእክቶች በፍጥነት እየላክሽ ነው። እባክሽ አንድ ደቂቃ ጠብቂና እንደገና ሞክሪ።",
    "fr": "🌸 Vous envoyez des messages très vite. Patientez une minute puis réessayez.",
}


@dataclass
class ChatResult:
    reply: str
    crisis: bool = False
    sources: list[str] = field(default_factory=list)


# --- tiny in-memory rate limiter (protects the free Groq quota) ---------------
_hits: dict[str, deque] = defaultdict(deque)


def rate_limited(session_id: str) -> bool:
    now = time.monotonic()
    q = _hits[memory.anon_key(session_id)]
    while q and now - q[0] > 60:
        q.popleft()
    if len(_hits) > 5000:  # drop idle entries so RAM stays small
        for k in [k for k, v in _hits.items() if not v]:
            del _hits[k]
    if len(q) >= settings.rate_limit_per_minute:
        return True
    q.append(now)
    return False


def _clean_history(history: list[dict]) -> list[dict]:
    out = []
    for m in history[-settings.memory_turns:]:
        role, content = m.get("role"), str(m.get("content", ""))[:2000]
        if role in ("user", "assistant") and content.strip():
            out.append({"role": role, "content": content})
    return out


async def respond(session_id: str, message: str, history: list[dict] | None = None, lang: str = "en") -> ChatResult:
    """`history` comes from the browser (web). When None (Telegram), short-lived RAM context is used.
    `lang` is the language she chose in the app (en / am / fr)."""
    message = (message or "").strip()[:2000]
    if not message:
        return ChatResult(reply="💕")

    lang = detect_lang(message, lang)
    server_side = history is None
    history = _clean_history(memory.recent(session_id) if server_side else history)

    def done(result: ChatResult) -> ChatResult:
        if server_side:
            memory.remember(session_id, message, result.reply)
        return result

    # 1. Deterministic crisis check: ALWAYS first, never rate-limited.
    if check_safety(message):
        return done(ChatResult(reply=crisis_response(lang), crisis=True))

    if rate_limited(session_id):
        return ChatResult(reply=SLOW_DOWN_MESSAGES[lang])

    # 2. LLM triage
    tri = await llm.triage(message, history)
    if tri.risk:
        log.info("Triage flagged a risk message; crisis response sent")
        return done(ChatResult(reply=crisis_response(lang), crisis=True))

    # 3. Retrieval
    chunks = await rag.search(tri.search_query)
    context = "\n\n---\n\n".join(c.content for c in chunks)
    sources = list(dict.fromkeys(c.source for c in chunks))  # unique, ordered

    # 4. Answer
    try:
        reply = await llm.answer(message, history, context, lang=lang)
    except Exception:
        log.exception("LLM answer failed")
        return ChatResult(reply=ERROR_MESSAGES[lang])
    if not reply:
        return ChatResult(reply=ERROR_MESSAGES[lang])
    return done(ChatResult(reply=reply, sources=sources))
