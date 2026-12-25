"""Recognise a message that is ONLY a greeting, and in which language.

Used by the Telegram bot to show the language picker and a short intro instead of
an AI reply. Anything longer than a greeting ("hi, I can't sleep") is NOT matched,
so it still goes through the normal chat and safety checks.
"""
from __future__ import annotations

from .safety import normalise

_GREETINGS = {
    "en": ["hi", "hii", "hiii", "hello", "helo", "hey", "hey there", "hi there", "hello there",
           "good morning", "good afternoon", "good evening", "start", "menu"],
    "am": ["selam", "salam", "selam new", "selam no", "selam nesh", "tena yistilign", "tenayistilign",
           "ሰላም", "ሰላም ነው", "ሰላም ነሽ", "ሰላም ነህ", "ሰላም ናችሁ", "ሰላም ለአንቺ", "ጤና ይስጥልኝ", "ጤና ይስጥልን",
           "እንደምን ነሽ", "እንደምን ነህ", "እንደምን አደርሽ", "እንደምን አደርክ", "እንደምን ዋልሽ", "እንደምን አመሸሽ", "ሃይ", "ሀይ"],
    "fr": ["bonjour", "bonsoir", "salut", "coucou", "allo", "bjr", "slt", "bonjour madame"],
}
_GREETING_LANG = {normalise(g): lang for lang, words in _GREETINGS.items() for g in words}


def greeting_lang(text: str) -> str | None:
    """Language of a greeting-only message ("ሰላም!", "Bonjour 👋"), else None."""
    return _GREETING_LANG.get(normalise(text))
