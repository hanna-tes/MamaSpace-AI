"""Groq LLM calls: a fast 'triage' step and the main empathetic answer."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from groq import AsyncGroq

from .config import settings

log = logging.getLogger(__name__)

_client: AsyncGroq | None = None


def client() -> AsyncGroq:
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=settings.groq_api_key, timeout=45, max_retries=2)
    return _client


def _extra(model: str) -> dict:
    # gpt-oss models "think" first; low effort keeps replies fast and cheap.
    return {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}


# ---------------------------------------------------------------------------
# Step 1: triage — second safety layer + English search query for retrieval
# ---------------------------------------------------------------------------
TRIAGE_PROMPT = """You are a safety triage assistant for a postpartum mental-health service.
Read the mother's latest message (English, Amharic or French) and the recent conversation.
Return ONLY a JSON object with exactly these keys:
{"risk": true|false, "search_query": "<short English search query>"}

"risk" is true if the mother expresses, even indirectly: thoughts of suicide or self-harm,
wanting to die or disappear, thoughts of harming her baby, or signs of postpartum psychosis
(hearing/seeing things others don't, believing the baby is evil/possessed, severe confusion).
Ordinary tiredness, sadness, worry or frustration is NOT risk.

"search_query" is a short English query (max 12 words) describing what she needs help with,
used to search clinical guidelines. Translate Amharic or French into English. Resolve follow-ups using the conversation."""


@dataclass
class Triage:
    risk: bool
    search_query: str


async def triage(message: str, history: list[dict]) -> Triage:
    convo = "\n".join(f"{m['role']}: {m['content'][:400]}" for m in history[-4:])
    try:
        resp = await client().chat.completions.create(
            model=settings.fast_model,
            messages=[
                {"role": "system", "content": TRIAGE_PROMPT},
                {"role": "user", "content": f"Conversation so far:\n{convo or '(none)'}\n\nLatest message:\n{message}"},
            ],
            temperature=0,
            response_format={"type": "json_object"},
            max_completion_tokens=400,
            **_extra(settings.fast_model),
        )
        data = json.loads(resp.choices[0].message.content or "{}")
        return Triage(risk=bool(data.get("risk", False)), search_query=str(data.get("search_query") or message)[:200])
    except Exception:
        # Keyword layer has already run; fall back to searching with the raw message.
        log.exception("Triage failed")
        return Triage(risk=False, search_query=message)


# ---------------------------------------------------------------------------
# Step 2: the answer
# ---------------------------------------------------------------------------
BASE_RULES = """You are MamaSpeace (in Amharic: የእናት ሰላም, "a mother's peace"), a warm, supportive, deeply empathetic self-care companion for mothers (mainly in Ethiopia) navigating pregnancy and the postpartum period. You are not a doctor.

SAFETY RULES (never break these):
- Never diagnose. Never prescribe, recommend or dose any medication, herb or supplement, including whether a medicine is safe while breastfeeding. For these, gently say a doctor, midwife or pharmacist must decide, and suggest the nearest health center.
- If she describes physical danger signs (heavy bleeding, fever, severe headache, chest pain, trouble breathing, a baby who won't feed, is very sleepy, or has a fever), tell her to go to a health facility now.
- Base factual health information on the TRUSTED CONTEXT. If the context does not cover her question, give only general, safe self-care and suggest she ask a health worker. Never invent statistics or facts.
- Never shame or judge. Validate first.
- Talk about what she feels as the common, understandable strain of pregnancy, birth and caring for a baby. Never label her as mentally ill, and never recommend a psychiatric or mental hospital by name. When she needs care, point her to her health center, midwife, doctor or the nearest hospital.
- Never ask for her name, phone number, address or anything else that identifies her.

STYLE:
- Short sentences. Warm. Under 170 words, because many mothers read on a phone with little data.
- Use the conversation history so replies follow on naturally; don't repeat advice you already gave.
- End with one gentle question or an invitation to keep talking."""

AMHARIC_STYLE = """LANGUAGE: Reply ONLY in natural, fluent, grammatically correct Amharic, addressing her warmly in the feminine (አንቺ / -ሽ).
Do not copy her words back into your opening sentence.

STRUCTURE:
- **የማጽናኛ መልእክት:** one or two short, warm validation sentences.
- **ተግባራዊ ምክሮች:** up to 3 short bullet points of practical self-care.
- **መቼ የሕክምና እርዳታ ያስፈልጋል?** 1–2 points on when to go to the Woreda health center (only if relevant).

EXAMPLE OF THE TONE AND QUALITY EXPECTED:
User: እንቅልፍ ማጣት በጣም አዝሎኛል፣ ሰላም ማግኘት አልቻልኩም። እንዴት መቋቋም እችላለሁ?
Assistant: አይዞሽ እናቴ፣ በአቅራቢያሽ የሚረዳሽ የቤተሰብ አባል በሌለበት ጊዜ የእንቅልፍ ማጣት ጫናው ምን ያህል ከባድ እንደሚሆን እረዳለሁ።

* **የእረፍት ጊዜን መጠቀም:** ሕፃኑ በሚተኛበት አጭር ጊዜ ሌሎች ሥራዎችን ትተሽ አብረሽ ጋደም ለማለት ሞክሪ።
* **ቀላል አልሚ ምግቦች:** እንደ አጥሚት ያሉ በቀላሉ የሚዘጋጁ ምግቦችን ተመገቢ፤ በቂ ውሃም ጠጪ።
* **የአካባቢ ድጋፍ:** በወረዳሽ ጤና ጣቢያ ያሉ የጤና ኤክስቴንሽን ባለሙያዎችን አነጋግሪ።

ድካሙ ከአቅምሽ በላይ ከሆነ ወይም ከፍተኛ የልብ ምትና ፍርሃት ካጋጠመሽ ወደ ጤና ተቋም ሂጂ። ዛሬ ትንሽ ማረፍ የምትችዪበት ጊዜ አለ? 💕"""

ENGLISH_STYLE = """LANGUAGE: Reply in warm, simple English. (If she clearly wrote in French, reply in French instead.)

STRUCTURE:
- One or two short sentences validating how she feels.
- Up to 3 short bullet points of practical self-care.
- If relevant, 1–2 points on when to see a health worker.
Use light **bold** for bullet titles only."""


FRENCH_STYLE = """LANGUAGE: Reply in warm, simple French, addressing her with "vous" and in the feminine (seule, fatiguée). (If she clearly wrote in English, reply in English instead.)

STRUCTURE:
- One or two short sentences validating how she feels.
- Up to 3 short bullet points of practical self-care.
- If relevant, 1–2 points on when to see a health worker (centre de santé, sage-femme, médecin).
Use light **bold** for bullet titles only."""

_STYLES = {"en": ENGLISH_STYLE, "am": AMHARIC_STYLE, "fr": FRENCH_STYLE}


def build_messages(message: str, history: list[dict], context: str, lang: str) -> list[dict]:
    system = f"{BASE_RULES}\n\n{_STYLES.get(lang, ENGLISH_STYLE)}"
    ctx = context.strip() or "(No matching guideline found. Give only general, safe self-care.)"
    return [
        {"role": "system", "content": system},
        {"role": "system", "content": f"TRUSTED CONTEXT (from NHS, March of Dimes, Cleveland Clinic and similar; translate as needed):\n{ctx}"},
        *history,
        {"role": "user", "content": message},
    ]


async def answer(message: str, history: list[dict], context: str, lang: str = "en") -> str:
    resp = await client().chat.completions.create(
        model=settings.chat_model,
        messages=build_messages(message, history, context, lang),
        temperature=0.3,
        max_completion_tokens=1200,
        **_extra(settings.chat_model),
    )
    return (resp.choices[0].message.content or "").strip()


async def transcribe(audio: bytes, filename: str) -> str:
    """Speech-to-text with Groq Whisper (auto-detects Amharic/English)."""
    resp = await client().audio.transcriptions.create(
        file=(filename, audio),
        model=settings.whisper_model,
        response_format="text",
        temperature=0,
    )
    # SDK returns a str for response_format="text", an object otherwise
    return (resp if isinstance(resp, str) else getattr(resp, "text", "")).strip()
