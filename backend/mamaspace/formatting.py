"""Convert the Markdown the LLM writes into Telegram-safe HTML.

Telegram's legacy "Markdown" mode does not understand **double asterisks** and
rejects messages with unbalanced * or _ characters, so a reply (even the crisis
message!) could fail to send. HTML mode with proper escaping is reliable.
"""
from __future__ import annotations

import html
import re

_BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)
_ITALIC = re.compile(r"(?<![\w*])_(.+?)_(?![\w*])", re.S)
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*(.+)$", re.M)
_BULLET = re.compile(r"^\s*[*\-]\s+", re.M)


def md_to_telegram_html(text: str) -> str:
    text = html.escape(text, quote=False)
    text = _HEADING.sub(r"<b>\1</b>", text)
    text = _BULLET.sub("• ", text)
    text = _BOLD.sub(r"<b>\1</b>", text)
    text = _ITALIC.sub(r"<i>\1</i>", text)
    return text


def strip_markdown(text: str) -> str:
    """Plain-text fallback if Telegram still rejects the HTML."""
    text = _BULLET.sub("• ", text)
    return text.replace("**", "").replace("__", "")
