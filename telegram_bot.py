"""Starts the MamaSpeace server on Render (API + Telegram webhook bot).

Render's Start Command for this service is `python telegram_bot.py`, so this file
launches the real server in backend/. (Equivalent Start Command:
`cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`.)
To test the bot on your laptop, use `cd backend && python -m mamaspace.telegram_bot` instead.
"""
import os
import sys
from pathlib import Path

backend = Path(__file__).resolve().parent / "backend"
os.chdir(backend)
sys.path.insert(0, str(backend))

import uvicorn  # noqa: E402

uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
