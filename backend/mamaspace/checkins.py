"""Mood check-ins and the Edinburgh Postnatal Depression Scale (EPDS), in en / am / fr.

Nothing here stores anything: answers are scored and returned. The web app keeps her
history on her own device.

EPDS source (free to reproduce with this citation):
  Cox, J.L., Holden, J.M., & Sagovsky, R. (1987). Detection of postnatal depression:
  Development of the 10-item Edinburgh Postnatal Depression Scale.
  British Journal of Psychiatry, 150, 782-786.

⚠️ TRANSLATIONS MUST BE CHECKED BEFORE LAUNCH. The English items are the original scale.
  • Amharic: DRAFT. Replace with the validated Amharic EPDS (Tesfaye M. et al., 2010,
    J Affect Disord, validation of the EPDS in Addis Ababa) and confirm cut-offs with a clinician.
  • French: written to follow the validated French version (Guedeney N. & Fermanian J., 1998,
    European Psychiatry); compare word-for-word against that publication.

Scoring: each answer is 0–3; `reverse` items list the highest score first.
Item 10 is the self-harm item: ANY score above 0 triggers the crisis response.
"""
from __future__ import annotations

from dataclasses import dataclass

from .safety import crisis_response, lang_or_default

INTRO = {
    "en": "In the past 7 days, which answer comes closest to how you have felt?",
    "am": "ባለፉት 7 ቀናት ውስጥ ስሜትሽን በተሻለ የሚገልጸውን መልስ ምረጪ።",
    "fr": "Au cours des 7 derniers jours, quelle réponse se rapproche le plus de ce que vous avez ressenti ?",
}

# Each item: {"q": {lang: text}, "o": [{lang: option}, ...] in display order, "reverse": bool}
_ITEMS = [
    {"q": {"en": "I have been able to laugh and see the funny side of things",
           "am": "መሳቅና የነገሮችን አስቂኝ ገጽታ ማየት ችያለሁ",
           "fr": "J'ai pu rire et prendre les choses du bon côté"},
     "o": [{"en": "As much as I always could", "am": "እንደ ድሮው ሁሉ", "fr": "Aussi souvent que d'habitude"},
           {"en": "Not quite so much now", "am": "አሁን ያን ያህል አይደለም", "fr": "Pas tout à fait autant"},
           {"en": "Definitely not so much now", "am": "በእርግጠኝነት አሁን ያን ያህል አይደለም", "fr": "Vraiment beaucoup moins souvent ces jours-ci"},
           {"en": "Not at all", "am": "በጭራሽ", "fr": "Absolument pas"}],
     "reverse": False},
    {"q": {"en": "I have looked forward with enjoyment to things",
           "am": "ነገሮችን በደስታ ስጠባበቅ ነበር",
           "fr": "Je me suis sentie confiante et joyeuse en pensant à l'avenir"},
     "o": [{"en": "As much as I ever did", "am": "እንደ ድሮው ሁሉ", "fr": "Autant que d'habitude"},
           {"en": "Rather less than I used to", "am": "ከበፊቱ ትንሽ ያነሰ", "fr": "Plutôt moins que d'habitude"},
           {"en": "Definitely less than I used to", "am": "ከበፊቱ በእርግጠኝነት ያነሰ", "fr": "Vraiment moins que d'habitude"},
           {"en": "Hardly at all", "am": "በጭራሽ ማለት ይቻላል", "fr": "Pratiquement pas"}],
     "reverse": False},
    {"q": {"en": "I have blamed myself unnecessarily when things went wrong",
           "am": "ነገሮች ሲበላሹ ያለ አግባብ ራሴን ወቅሻለሁ",
           "fr": "Je me suis reproché, sans raison, d'être responsable quand les choses allaient mal"},
     "o": [{"en": "Yes, most of the time", "am": "አዎ፣ አብዛኛውን ጊዜ", "fr": "Oui, la plupart du temps"},
           {"en": "Yes, some of the time", "am": "አዎ፣ አንዳንድ ጊዜ", "fr": "Oui, parfois"},
           {"en": "Not very often", "am": "ብዙ ጊዜ አይደለም", "fr": "Pas très souvent"},
           {"en": "No, never", "am": "አይ፣ በጭራሽ", "fr": "Non, jamais"}],
     "reverse": True},
    {"q": {"en": "I have been anxious or worried for no good reason",
           "am": "ያለ በቂ ምክንያት ተጨንቄያለሁ ወይም ተሸብሬያለሁ",
           "fr": "Je me suis sentie inquiète ou soucieuse sans motif"},
     "o": [{"en": "No, not at all", "am": "አይ፣ በጭራሽ", "fr": "Non, pas du tout"},
           {"en": "Hardly ever", "am": "እምብዛም", "fr": "Presque jamais"},
           {"en": "Yes, sometimes", "am": "አዎ፣ አንዳንድ ጊዜ", "fr": "Oui, parfois"},
           {"en": "Yes, very often", "am": "አዎ፣ በጣም ብዙ ጊዜ", "fr": "Oui, très souvent"}],
     "reverse": False},
    {"q": {"en": "I have felt scared or panicky for no very good reason",
           "am": "ያለ በቂ ምክንያት ፍርሃት ወይም ድንጋጤ ተሰምቶኛል",
           "fr": "Je me suis sentie effrayée ou paniquée sans vraiment de raison"},
     "o": [{"en": "Yes, quite a lot", "am": "አዎ፣ በጣም ብዙ", "fr": "Oui, vraiment souvent"},
           {"en": "Yes, sometimes", "am": "አዎ፣ አንዳንድ ጊዜ", "fr": "Oui, parfois"},
           {"en": "No, not much", "am": "አይ፣ ብዙም አይደለም", "fr": "Non, pas très souvent"},
           {"en": "No, not at all", "am": "አይ፣ በጭራሽ", "fr": "Non, pas du tout"}],
     "reverse": True},
    {"q": {"en": "Things have been getting on top of me",
           "am": "ነገሮች ከአቅሜ በላይ ሆነውብኛል",
           "fr": "J'ai eu tendance à me sentir dépassée par les événements"},
     "o": [{"en": "Yes, most of the time I haven't been able to cope at all",
            "am": "አዎ፣ አብዛኛውን ጊዜ ጭራሽ መቋቋም አልቻልኩም",
            "fr": "Oui, la plupart du temps, je me suis sentie incapable de faire face aux situations"},
           {"en": "Yes, sometimes I haven't been coping as well as usual",
            "am": "አዎ፣ አንዳንድ ጊዜ እንደወትሮው መቋቋም አልቻልኩም",
            "fr": "Oui, parfois, je ne me suis pas sentie aussi capable de faire face que d'habitude"},
           {"en": "No, most of the time I have coped quite well",
            "am": "አይ፣ አብዛኛውን ጊዜ በደንብ ተቋቁሜያለሁ",
            "fr": "Non, j'ai pu faire face à la plupart des situations"},
           {"en": "No, I have been coping as well as ever",
            "am": "አይ፣ እንደወትሮው በደንብ እየተቋቋምኩ ነው",
            "fr": "Non, je me suis sentie aussi efficace que d'habitude"}],
     "reverse": True},
    {"q": {"en": "I have been so unhappy that I have had difficulty sleeping",
           "am": "በጣም ደስተኛ ባለመሆኔ ለመተኛት ተቸግሬያለሁ",
           "fr": "Je me suis sentie si malheureuse que j'ai eu des problèmes de sommeil"},
     "o": [{"en": "Yes, most of the time", "am": "አዎ፣ አብዛኛውን ጊዜ", "fr": "Oui, la plupart du temps"},
           {"en": "Yes, sometimes", "am": "አዎ፣ አንዳንድ ጊዜ", "fr": "Oui, parfois"},
           {"en": "Not very often", "am": "ብዙ ጊዜ አይደለም", "fr": "Pas très souvent"},
           {"en": "No, not at all", "am": "አይ፣ በጭራሽ", "fr": "Non, pas du tout"}],
     "reverse": True},
    {"q": {"en": "I have felt sad or miserable",
           "am": "ሐዘን ወይም ጭንቀት ተሰምቶኛል",
           "fr": "Je me suis sentie triste ou peu heureuse"},
     "o": [{"en": "Yes, most of the time", "am": "አዎ፣ አብዛኛውን ጊዜ", "fr": "Oui, la plupart du temps"},
           {"en": "Yes, quite often", "am": "አዎ፣ በተደጋጋሚ", "fr": "Oui, très souvent"},
           {"en": "Not very often", "am": "ብዙ ጊዜ አይደለም", "fr": "Pas très souvent"},
           {"en": "No, not at all", "am": "አይ፣ በጭራሽ", "fr": "Non, pas du tout"}],
     "reverse": True},
    {"q": {"en": "I have been so unhappy that I have been crying",
           "am": "በጣም ደስተኛ ባለመሆኔ አልቅሻለሁ",
           "fr": "Je me suis sentie si malheureuse que j'en ai pleuré"},
     "o": [{"en": "Yes, most of the time", "am": "አዎ፣ አብዛኛውን ጊዜ", "fr": "Oui, la plupart du temps"},
           {"en": "Yes, quite often", "am": "አዎ፣ በተደጋጋሚ", "fr": "Oui, très souvent"},
           {"en": "Only occasionally", "am": "አልፎ አልፎ ብቻ", "fr": "Seulement de temps en temps"},
           {"en": "No, never", "am": "አይ፣ በጭራሽ", "fr": "Non, jamais"}],
     "reverse": True},
    {"q": {"en": "The thought of harming myself has occurred to me",
           "am": "ራሴን የመጉዳት ሐሳብ መጥቶብኛል",
           "fr": "Il m'est arrivé de penser à me faire du mal"},
     "o": [{"en": "Yes, quite often", "am": "አዎ፣ በተደጋጋሚ", "fr": "Oui, très souvent"},
           {"en": "Sometimes", "am": "አንዳንድ ጊዜ", "fr": "Parfois"},
           {"en": "Hardly ever", "am": "እምብዛም", "fr": "Presque jamais"},
           {"en": "Never", "am": "በጭራሽ", "fr": "Jamais"}],
     "reverse": True},
]


def questions(lang: str = "en") -> dict:
    lang = lang_or_default(lang)
    return {
        "intro": INTRO[lang],
        "questions": [
            {
                "number": n + 1,
                "text": item["q"][lang],
                "options": [
                    {"label": opt[lang], "score": (3 - k) if item["reverse"] else k}
                    for k, opt in enumerate(item["o"])
                ],
            }
            for n, item in enumerate(_ITEMS)
        ],
    }


@dataclass
class EpdsResult:
    total: int
    band: str  # "low" | "possible" | "high"
    self_harm: bool
    message: str


_BANDS = {
    "low": {
        "en": "Your answers don't suggest depression right now. Keep caring for yourself, and come back any time things feel heavier.",
        "am": "መልሶችሽ አሁን ላይ የድብርት ምልክት አያሳዩም። ራስሽን መንከባከብ ቀጥዪ፤ ነገሮች ሲከብዱሽ በማንኛውም ጊዜ ተመለሺ።",
        "fr": "Vos réponses ne suggèrent pas de dépression pour le moment. Continuez à prendre soin de vous, et revenez dès que les choses deviennent plus lourdes.",
    },
    "possible": {
        "en": "Some of your answers suggest you may be struggling. Please talk to a health worker at your health center soon, and try this check again in 2 weeks.",
        "am": "አንዳንድ መልሶችሽ እየተቸገርሽ ሊሆን እንደሚችል ያሳያሉ። እባክሽ በቅርቡ በጤና ጣቢያሽ የጤና ባለሙያ አነጋግሪ፤ ከ2 ሳምንት በኋላ እንደገና ሞክሪው።",
        "fr": "Certaines de vos réponses suggèrent que vous traversez un moment difficile. Parlez-en bientôt à un professionnel de votre centre de santé, et refaites ce test dans 2 semaines.",
    },
    "high": {
        "en": "Your answers suggest you may have postpartum depression. This is very common, it is not your fault, and it can be treated. Please see a health worker or doctor this week and show them this score.",
        "am": "መልሶችሽ የድህረ ወሊድ ድብርት ሊኖርብሽ እንደሚችል ያሳያሉ። ይህ በጣም የተለመደ ነው፤ ያንቺ ጥፋት አይደለም፤ ይታከማልም። እባክሽ በዚህ ሳምንት የጤና ባለሙያ ወይም ሐኪም አግኚና ይህንን ውጤት አሳያቸው።",
        "fr": "Vos réponses suggèrent une possible dépression du post-partum. C'est très fréquent, ce n'est pas votre faute, et cela se soigne. Consultez un professionnel de santé ou un médecin cette semaine et montrez-lui ce score.",
    },
}
DISCLAIMER = {
    "en": "This is a screening check, not a diagnosis.",
    "am": "ይህ የቅድመ ምርመራ መጠይቅ እንጂ የሕክምና ምርመራ አይደለም።",
    "fr": "Ceci est un questionnaire de dépistage, pas un diagnostic.",
}


def score_epds(answers: list[int], lang: str = "en") -> EpdsResult:
    if len(answers) != 10 or any(a not in (0, 1, 2, 3) for a in answers):
        raise ValueError("EPDS needs exactly 10 answers, each scored 0-3")
    lang = lang_or_default(lang)
    total = sum(answers)
    band = "high" if total >= 13 else "possible" if total >= 10 else "low"
    self_harm = answers[9] > 0
    msg = f"{_BANDS[band][lang]}\n\n_{DISCLAIMER[lang]}_"
    if self_harm:
        msg = crisis_response(lang) + "\n\n" + msg
    return EpdsResult(total=total, band=band, self_harm=self_harm, message=msg)


# ---------------------------------------------------------------------------
# Mood check-in
# ---------------------------------------------------------------------------
MOOD_EMOJI = {1: "😞", 2: "😔", 3: "😐", 4: "🙂", 5: "😊"}
MOOD_LABELS = {
    "en": {1: "Very low", 2: "Low", 3: "Okay", 4: "Good", 5: "Great"},
    "am": {1: "በጣም ዝቅ ያለ", 2: "ዝቅ ያለ", 3: "ደህና", 4: "ጥሩ", 5: "በጣም ጥሩ"},
    "fr": {1: "Très mal", 2: "Pas bien", 3: "Ça va", 4: "Bien", 5: "Très bien"},
}

_MOOD_REPLY = {
    "low": {
        "en": "Thank you for telling me, mama. Hard days are real, and you don't have to carry them alone. Would you like to talk about it?",
        "am": "ስለነገርሽኝ አመሰግናለሁ እናቴ። ከባድ ቀናት ያጋጥማሉ፤ ብቻሽን መሸከም የለብሽም። ስለሱ ማውራት ትፈልጊያለሽ?",
        "fr": "Merci de me le dire, maman. Les jours difficiles existent, et vous n'avez pas à les porter seule. Voulez-vous en parler ?",
    },
    "ok": {
        "en": "Thank you for checking in. Even an okay day is worth noticing. Be gentle with yourself today. 💕",
        "am": "ስለገባሽ አመሰግናለሁ። ደህና የሆነ ቀንም ትልቅ ነው። ዛሬ ለራስሽ ደግ ሁኚ። 💕",
        "fr": "Merci d'avoir pris ce moment. Même une journée correcte mérite d'être remarquée. Soyez douce avec vous-même aujourd'hui. 💕",
    },
    "good": {
        "en": "I'm so glad to hear that! What helped today? Remember it for harder days. 🌸",
        "am": "በመስማቴ በጣም ደስ ብሎኛል! ዛሬ ምን ረዳሽ? ለከባድ ቀናት አስታውሺው። 🌸",
        "fr": "Je suis tellement contente de l'entendre ! Qu'est-ce qui vous a aidée aujourd'hui ? Gardez-le en tête pour les jours plus durs. 🌸",
    },
    "streak": {
        "en": "I've noticed you've felt low for several check-ins in a row. Taking the 2-minute emotional wellbeing check (EPDS) could help you and a health worker understand what's going on.",
        "am": "ለተከታታይ ቀናት ዝቅ ያለ ስሜት እንደተሰማሽ አስተውያለሁ። የ2 ደቂቃውን የስሜት ጤንነት መጠይቅ (EPDS) መሙላት አንቺና የጤና ባለሙያ ሁኔታውን እንድትረዱ ሊያግዝ ይችላል።",
        "fr": "J'ai remarqué que vous vous sentez mal depuis plusieurs check-ins d'affilée. Le questionnaire de bien-être émotionnel (EPDS) de 2 minutes pourrait vous aider, vous et un professionnel de santé, à comprendre ce qui se passe.",
    },
}


def mood_reply(mood: int, recent: list[int], lang: str = "en") -> str:
    """`recent` = her latest moods, most recent first, INCLUDING today's."""
    lang = lang_or_default(lang)
    key = "low" if mood <= 2 else "ok" if mood == 3 else "good"
    text = _MOOD_REPLY[key][lang]
    if len(recent) >= 3 and all(m <= 2 for m in recent[:3]):
        text += "\n\n" + _MOOD_REPLY["streak"][lang]
    return text
