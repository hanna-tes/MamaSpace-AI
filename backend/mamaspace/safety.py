"""Deterministic crisis detection (English, Amharic, French), shared by web and Telegram.

This is the ONLY place crisis keywords and the crisis message live, so the web
app and Telegram can never drift apart again.

Layer 1 (this file): keyword/phrase matching in English and Amharic. No LLM involved.
Layer 2 (llm.py):    a small, fast model also flags risk phrased in ways the list misses.
If either layer fires, the LLM answer is skipped and CRISIS_RESPONSE is sent.

⚠️ Clinical review: the phrase lists and the crisis message should be reviewed by a
clinician and a native Amharic speaker before public launch. Add phrases freely;
false positives (showing help numbers when not needed) are far safer than misses.
"""
from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# Amharic spelling normalisation
# ---------------------------------------------------------------------------
# Amharic has several letters that sound identical and are used interchangeably
# (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ, ጸ/ፀ). "ሕፃኑን" and "ህጻኑን" are the same word, so we fold every
# variant to one canonical row before matching. Each row has 8 consecutive code points.
_FOLD_ROWS = {
    0x1210: 0x1200,  # ሐ → ሀ
    0x1280: 0x1200,  # ኀ → ሀ
    0x1220: 0x1230,  # ሠ → ሰ
    0x12D0: 0x12A0,  # ዐ → አ
    0x1340: 0x1338,  # ፀ → ጸ
}
_FOLD = {src + i: dst + i for src, dst in _FOLD_ROWS.items() for i in range(8)}

_ETHIOPIC = re.compile(r"[ሀ-፿]")
_PUNCT = re.compile(r"[^\w\sሀ-፟]", re.UNICODE)  # keeps letters, digits, Ethiopic syllables
_ETHIOPIC_PUNCT = re.compile(r"[፠-፨]")  # ። ፣ ፤ ፥ ፦ ፧ ፨ …


_LATIN_ACCENTS = re.compile(r"[\u0300-\u036f]")


def normalise(text: str) -> str:
    # Strip Latin accents (é → e) so "suicidé"/"suicide" match; Ethiopic is untouched.
    text = _LATIN_ACCENTS.sub("", unicodedata.normalize("NFD", text or ""))
    text = unicodedata.normalize("NFC", text).lower()
    text = text.translate(_FOLD)
    text = text.replace("'", "").replace("’", "")  # don't -> dont
    text = _ETHIOPIC_PUNCT.sub(" ", text)
    text = _PUNCT.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def is_amharic(text: str) -> bool:
    """True if the message is mostly written in Ethiopic (Ge'ez) script."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    ethiopic = sum(1 for c in letters if _ETHIOPIC.match(c))
    return ethiopic / len(letters) >= 0.3


def detect_lang(text: str, preferred: str = "en") -> str:
    """Ethiopic script → Amharic; otherwise the language she chose (English or French)."""
    if is_amharic(text):
        return "am"
    return preferred if preferred in LANGS else "en"


LANGS = ("en", "am", "fr")


def lang_or_default(lang: str | None) -> str:
    return lang if lang in LANGS else "en"


# ---------------------------------------------------------------------------
# Phrase lists. All languages are always checked, whatever language she chose.
# ---------------------------------------------------------------------------
ENGLISH_CRISIS_PHRASES = [
    # suicide / self-harm
    "suicide", "suicidal", "kill myself", "killing myself", "end my life", "end it all",
    "take my own life", "take my life", "hurt myself", "harm myself", "self harm",
    "cut myself", "want to die", "wanna die", "wish i was dead", "wish i were dead",
    "better off dead", "better off without me", "no reason to live",
    "dont want to live", "do not want to live", "dont want to be alive",
    "not want to wake up", "dont want to wake up",
    # harm to baby
    "hurt the baby", "harm the baby", "hurt my baby", "harm my baby", "kill my baby",
    "kill the baby", "shake the baby", "shake my baby", "smother", "hurt my child",
    "harm my child",
    # postpartum psychosis warning signs (medical emergency)
    "postpartum psychosis", "hallucination", "hallucinations", "hallucinating",
    "hearing voices", "voices telling me",
]

FRENCH_CRISIS_PHRASES = [
    # suicide / self-harm  (accents and apostrophes are removed before matching)
    "suicide", "suicidaire", "me suicider", "je veux me tuer", "vais me tuer", "veux me tuer",
    "en finir", "mettre fin a mes jours", "mettre fin a ma vie", "envie de mourir",
    "je veux mourir", "veux mourir", "plus envie de vivre", "ne veux plus vivre",
    "pas envie de vivre", "me faire du mal", "me blesser", "me scarifier",
    "mieux sans moi", "mieux si jetais morte", "mieux si jetais mort", "plus de raison de vivre",
    "ne plus me reveiller",
    # harm to baby
    "faire du mal au bebe", "faire du mal a mon bebe", "faire du mal a mon enfant",
    "blesser mon bebe", "blesser le bebe", "secouer le bebe", "secouer mon bebe",
    "tuer mon bebe", "tuer le bebe", "etouffer le bebe",
    # psychosis signs
    "psychose", "hallucination", "hallucinations", "jentends des voix", "entendre des voix",
    "des voix me disent",
]

AMHARIC_CRISIS_PHRASES = [
    # suicide / self-harm
    "ራሴን ማጥፋት", "ራሴን አጠፋለሁ", "ራሴን ላጠፋ", "ራሴን መግደል", "ራሴን እገድላለሁ",
    "ራሴን ልገድል", "ራሴን መጉዳት", "ራሴን እጎዳለሁ", "ራሴን ልጎዳ", "ራስን ማጥፋት",
    "ሕይወቴን ማጥፋት", "ሕይወቴን ላጠፋ", "ሕይወቴን አጠፋለሁ",
    "መሞት እፈልጋለሁ", "መሞት እፈልጋለው", "ብሞት ይሻላል", "ብሞት ይሻለኛል", "ምነው በሞትኩ",
    "መኖር አልፈልግም", "መኖር ሰልችቶኛል", "መኖር ደክሞኛል",
    # harm to baby
    "ሕፃኑን መጉዳት", "ሕፃኑን እጎዳለሁ", "ሕፃኑን ልጎዳ", "ልጄን መጉዳት", "ልጄን እጎዳለሁ",
    "ልጄን ልጎዳ", "ልጄን መግደል", "ልጄን እገድላለሁ",
    # psychosis signs
    "ድምፅ እሰማለሁ", "ድምጾች እሰማለሁ",
]

_LATIN = sorted({normalise(p) for p in ENGLISH_CRISIS_PHRASES + FRENCH_CRISIS_PHRASES})
_AM = [normalise(p) for p in AMHARIC_CRISIS_PHRASES]


def check_safety(user_input: str) -> bool:
    """Return True if the message contains a crisis signal (English, French or Amharic)."""
    text = normalise(user_input)
    if not text:
        return False
    padded = f" {text} "
    # Latin scripts: whole-word phrase match ("kill myself" must not match "skill myselfie")
    if any(f" {p} " in padded for p in _LATIN):
        return True
    # Amharic attaches prefixes/suffixes (እራሴን, ራሴንም), so substring match is right here.
    return any(p in text for p in _AM)


# ---------------------------------------------------------------------------
# Crisis responses, one per language (Markdown; Telegram converts to HTML)
# ---------------------------------------------------------------------------
# Numbers checked Nov 2026 against UK FCDO, Wikipedia and Ethiopian Red Cross listings:
# 907 = ambulance (Ethiopian Red Cross), 991 = police. ⚠️ Re-verify locally before launch.
# Deliberately no named psychiatric hospital: mothers are exhausted and need care,
# and naming one can feel stigmatising.
EMERGENCY_NUMBERS = {"ambulance": "907", "police": "991"}
_A, _P = EMERGENCY_NUMBERS["ambulance"], EMERGENCY_NUMBERS["police"]

CRISIS_RESPONSES = {
    "en": f"""🌸 **You are not alone, and your life is precious.**

I can hear how much pain you are in. Please reach out for help right now.

🚑 **Ambulance:** call **{_A}**
👮 **Police:** call **{_P}**
🏥 **Hospital:** go to the emergency room of the nearest hospital
🤝 **Health center:** your Woreda health center, midwife or a doctor you trust
💕 **Do not stay alone:** ask a family member, neighbour or friend to be with you now

If your baby is with you and you feel you might hurt them, put the baby somewhere safe (like their bed) and call for help.

Exhaustion and sadness after birth are common, and they are not your fault. This feeling can get better with the right help. 💕""",
    "am": f"""🌸 **ብቻሽን አይደለሽም፤ ሕይወትሽ እጅግ ውድ ነው።**

በጣም እየተቸገርሽ እንደሆነ ይሰማኛል። እባክሽ አሁኑኑ እርዳታ አግኚ።

🚑 **አምቡላንስ:** **{_A}** ደውዪ
👮 **ፖሊስ:** **{_P}** ደውዪ
🏥 **ሆስፒታል:** በአቅራቢያሽ ወዳለ ሆስፒታል የድንገተኛ ክፍል ሂጂ
🤝 **ጤና ጣቢያ:** የወረዳሽ ጤና ጣቢያ፣ አዋላጅ ነርስ ወይም የምታምኚው ሐኪም
💕 **ብቻሽን አትሁኚ:** አሁን አብሮሽ እንዲሆን የቤተሰብ አባል፣ ጎረቤት ወይም ጓደኛ ጥሪ

ሕፃኑን የመጉዳት ሐሳብ ካለሽ ሕፃኑን በደህና ቦታ (ለምሳሌ አልጋው ላይ) አስቀምጪና እርዳታ ጥሪ።

ከወሊድ በኋላ የሚመጣ ድካምና ሐዘን የተለመደ ነው፤ ያንቺ ጥፋት አይደለም። ይህ ስሜት በትክክለኛ እርዳታ ይሻሻላል። 💕""",
    "fr": f"""🌸 **Vous n'êtes pas seule, et votre vie est précieuse.**

Je sens à quel point vous souffrez. S'il vous plaît, demandez de l'aide dès maintenant.

🚑 **Ambulance :** appelez le **{_A}**
👮 **Police :** appelez le **{_P}**
🏥 **Hôpital :** allez aux urgences de l'hôpital le plus proche
🤝 **Centre de santé :** votre centre de santé, une sage-femme ou un médecin de confiance
💕 **Ne restez pas seule :** demandez à un proche, une voisine ou une amie de venir près de vous maintenant

Si votre bébé est avec vous et que vous avez peur de lui faire du mal, posez-le dans un endroit sûr (comme son lit) et appelez à l'aide.

L'épuisement et la tristesse après la naissance sont fréquents, et ce n'est pas votre faute. Avec la bonne aide, ce sentiment peut s'améliorer. 💕""",
}

# Kept for backwards compatibility: the English version.
CRISIS_RESPONSE = CRISIS_RESPONSES["en"]


def crisis_response(lang: str = "en") -> str:
    return CRISIS_RESPONSES[lang_or_default(lang)]
