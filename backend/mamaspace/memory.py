"""Short-term conversation context. NOTHING about a mother is ever saved.

Privacy design:
  • Web: the conversation lives only on the mother's own phone/browser. The browser
    sends the last few messages along with each new one; the server keeps nothing.
  • Telegram: the conversation lives in her Telegram chat. The bot can't read Telegram
    history, so it keeps the last few messages in server RAM only:
      - never written to the database, disk or logs
      - keyed by a one-way hash, not her Telegram id
      - wiped after MEMORY_MINUTES of silence (default 30), on /forget, and on every restart
    Set MEMORY_MINUTES=0 to turn even this off (each message is then answered on its own,
    except that replying to one of the bot's messages still gives it that message as context).
"""
from __future__ import annotations

import hashlib
import time
from collections import OrderedDict

from .config import settings

_MAX_SESSIONS = 5000  # hard cap so RAM can't grow without limit

# key -> (last_used_monotonic, [messages])
_store: "OrderedDict[str, tuple[float, list[dict]]]" = OrderedDict()


def anon_key(session_id: str) -> str:
    """One-way hash: the raw chat id never sits in memory alongside messages."""
    return hashlib.sha256(f"mamaspace:{session_id}".encode()).hexdigest()[:32]


def _ttl() -> float:
    return settings.memory_minutes * 60


def _sweep(now: float) -> None:
    ttl = _ttl()
    while _store:
        key, (ts, _) = next(iter(_store.items()))
        if now - ts > ttl or len(_store) > _MAX_SESSIONS:
            _store.popitem(last=False)
        else:
            break


def recent(session_id: str) -> list[dict]:
    if settings.memory_minutes <= 0:
        return []
    now = time.monotonic()
    _sweep(now)
    key = anon_key(session_id)
    entry = _store.get(key)
    if not entry:
        return []
    if now - entry[0] > _ttl():  # check this entry's own age; never rely on sweep order
        _store.pop(key, None)
        return []
    return list(entry[1])


def remember(session_id: str, user_text: str, assistant_text: str) -> None:
    if settings.memory_minutes <= 0:
        return
    now = time.monotonic()
    key = anon_key(session_id)
    _, msgs = _store.pop(key, (now, []))
    msgs = (msgs + [{"role": "user", "content": user_text}, {"role": "assistant", "content": assistant_text}])[
        -settings.memory_turns:
    ]
    _store[key] = (now, msgs)  # re-insert at the end (most recently used)
    _sweep(now)


def forget(session_id: str) -> None:
    _store.pop(anon_key(session_id), None)
