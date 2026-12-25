"""MamaSpeace API: serves the Next.js web app AND receives Telegram webhooks.

Privacy: this server stores nothing about mothers. No messages, check-ins or ids are
written to the database or logs. See mamaspace/memory.py.

Run locally:   uvicorn main:app --reload --port 8000
On Render:     uvicorn main:app --host 0.0.0.0 --port $PORT
"""
from __future__ import annotations

import logging
import re
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from mamaspace import chat, checkins, db, llm, rag
from mamaspace.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # its request logs include the Telegram bot token
log = logging.getLogger("mamaspace")

telegram_app = None  # set in lifespan when TELEGRAM_BOT_TOKEN is configured


@asynccontextmanager
async def lifespan(app: FastAPI):
    global telegram_app
    await db.open_pool()
    await rag.warm_up()

    if settings.telegram_token and settings.public_url:
        from telegram import Update

        from mamaspace import telegram_bot

        try:
            tg = telegram_bot.build_application(webhook=True)
            await tg.initialize()
            await tg.start()
            url = f"{settings.public_url}{telegram_bot.WEBHOOK_PATH}"
            await tg.bot.set_webhook(
                url=url,
                secret_token=telegram_bot.webhook_secret(),
                allowed_updates=Update.ALL_TYPES,
            )
            await telegram_bot.set_commands(tg)
            telegram_app = tg
            log.info("Telegram webhook set to %s", url)
        except Exception:
            # A bad token must not take the website down with it.
            log.exception("Telegram setup failed; the web API will still run")
    elif settings.telegram_token:
        log.warning("TELEGRAM_BOT_TOKEN set but no PUBLIC_URL/RENDER_EXTERNAL_URL: webhook not registered.")

    yield

    if telegram_app is not None:
        await telegram_app.stop()
        await telegram_app.shutdown()
    await db.close_pool()


app = FastAPI(title="MamaSpeace API", version="2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _web_session(raw: str) -> str:
    if not _SESSION_RE.match(raw or ""):
        raise HTTPException(400, "Invalid session id")
    return f"web:{raw}"


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/health")
async def health():
    """Also handy for a free uptime pinger to keep the Render instance awake."""
    return {"ok": True, "db": db.available(), "telegram": telegram_app is not None}


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------
class HistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatIn(BaseModel):
    session_id: str  # random id from the browser, used only for rate limiting
    message: str = Field(min_length=1, max_length=2000)
    # The conversation lives on her device; the browser sends recent turns for context.
    history: list[HistoryItem] = Field(default_factory=list, max_length=12)
    lang: Literal["en", "am", "fr"] = "en"  # the language she chose in the app


class ChatOut(BaseModel):
    reply: str
    crisis: bool
    sources: list[str]


@app.post("/api/chat", response_model=ChatOut)
async def api_chat(body: ChatIn):
    history = [h.model_dump() for h in body.history]
    result = await chat.respond(_web_session(body.session_id), body.message, history=history, lang=body.lang)
    return ChatOut(reply=result.reply, crisis=result.crisis, sources=result.sources)


@app.post("/api/transcribe")
async def api_transcribe(audio: UploadFile = File(...)):
    data = await audio.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "Recording too long")
    try:
        text = await llm.transcribe(data, audio.filename or "voice.webm")
    except Exception:
        log.exception("Transcription failed")
        raise HTTPException(502, "Could not transcribe")
    return {"text": text}


# ---------------------------------------------------------------------------
# Check-ins
# ---------------------------------------------------------------------------
@app.get("/api/epds")
async def api_epds_questions(lang: str = "en"):
    return checkins.questions(lang)


class EpdsIn(BaseModel):
    answers: list[int]
    lang: str = "en"

    @field_validator("answers")
    @classmethod
    def _ten(cls, v):
        if len(v) != 10 or any(a not in (0, 1, 2, 3) for a in v):
            raise ValueError("answers must be 10 integers between 0 and 3")
        return v


@app.post("/api/epds")
async def api_epds_submit(body: EpdsIn):
    """Scores the answers and returns the result. Nothing is stored; her browser keeps her history."""
    result = checkins.score_epds(body.answers, body.lang)
    return {"total": result.total, "band": result.band, "self_harm": result.self_harm, "message": result.message}


class MoodIn(BaseModel):
    mood: int = Field(ge=1, le=5)
    # Her last few moods, most recent first, sent from her own device (for the low-mood nudge).
    recent: list[int] = Field(default_factory=list, max_length=7)
    lang: str = "en"


@app.post("/api/mood")
async def api_mood(body: MoodIn):
    recent = [body.mood] + [m for m in body.recent if 1 <= m <= 5]
    return {"message": checkins.mood_reply(body.mood, recent, body.lang)}


# ---------------------------------------------------------------------------
# Telegram webhook
# ---------------------------------------------------------------------------
@app.post("/telegram/webhook")
async def telegram_webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    if telegram_app is None:
        raise HTTPException(503, "Telegram not configured")
    from telegram import Update

    from mamaspace.telegram_bot import webhook_secret

    if x_telegram_bot_api_secret_token != webhook_secret():
        raise HTTPException(403, "Bad secret")
    update = Update.de_json(await request.json(), telegram_app.bot)
    # Queue it and return 200 at once, so Telegram never times out while the LLM thinks.
    await telegram_app.update_queue.put(update)
    return Response(status_code=200)
