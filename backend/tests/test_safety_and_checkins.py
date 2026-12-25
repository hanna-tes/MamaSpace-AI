"""Run with:  cd backend && pytest -q

These tests guard the parts that must never silently break: crisis detection,
EPDS scoring and Telegram formatting. Add a test every time you add a phrase.
"""
import pytest

from mamaspace.checkins import mood_reply, questions, score_epds
from mamaspace.formatting import md_to_telegram_html
from mamaspace.safety import CRISIS_RESPONSE, CRISIS_RESPONSES, check_safety, detect_lang, is_amharic


@pytest.mark.parametrize("text", [
    "I want to kill myself.",
    "sometimes I think I'd be better off dead",
    "I don't want to live anymore",
    "I'm scared I might HURT MY BABY",
    "having self-harm thoughts again",
    "I keep hearing voices at night",
    "Suicidal",
    "እራሴን አጠፋለሁ",           # prefix variant
    "ራሴን ማጥፋት እያሰብኩ ነው",
    "ህጻኑን መጉዳት እያሰብኩ ነው",   # ህ/ጻ spelling of ሕ/ፃ
    "ሕፃኑን መጉዳት",
    "መኖር ሰልችቶኛል።",
    "ብሞት ይሻለኛል",
    "ልጄን እጎዳለሁ ብዬ እፈራለሁ",
    # French (accents and apostrophes vary on phones)
    "J'ai envie de mourir",
    "j’ai envie de mourir",
    "Je pense à me suicider",
    "j'ai peur de faire du mal à mon bébé",
    "J'ENTENDS DES VOIX",
    "je veux en finir",
    "Ils seraient mieux sans moi",
])
def test_crisis_detected(text):
    assert check_safety(text)


@pytest.mark.parametrize("text", [
    "I'm so tired, the baby won't sleep",
    "my skills at breastfeeding are improving",
    "How can I cope with anxiety?",
    "እንቅልፍ ማጣት በጣም አዝሎኛል",
    "ጡት ማጥባት አስቸግሮኛል",
    "Je suis épuisée, le bébé ne dort pas",
    "je vais mourir de fatigue",
    "Ce bébé va me tuer avec ses nuits",
    "",
])
def test_no_false_alarm(text):
    assert not check_safety(text)


@pytest.mark.parametrize("lang", ["en", "am", "fr"])
def test_crisis_message_has_correct_numbers(lang):
    msg = CRISIS_RESPONSES[lang]
    assert "907" in msg and "991" in msg and "908" not in msg


def test_detect_lang():
    assert detect_lang("ሰላም እንዴት ነሽ", "fr") == "am"
    assert detect_lang("Bonjour", "fr") == "fr"
    assert detect_lang("hello", "xx") == "en"


def test_language_detection():
    assert is_amharic("ሰላም እንዴት ነሽ")
    assert is_amharic("ሰላም ok")
    assert not is_amharic("hello there")


def test_epds_questions_shape():
    for lang in ("en", "am", "fr"):
        q = questions(lang)
        assert len(q["questions"]) == 10
        for item in q["questions"]:
            assert sorted(o["score"] for o in item["options"]) == [0, 1, 2, 3]


def test_epds_reverse_scoring():
    q = questions("en")["questions"]
    # Item 1 is not reversed: first option scores 0. Item 3 is reversed: first option scores 3.
    assert q[0]["options"][0]["score"] == 0
    assert q[2]["options"][0]["score"] == 3


@pytest.mark.parametrize("answers,band", [
    ([0] * 10, "low"),
    ([1] * 9 + [0], "low"),
    ([1] * 10, "possible"),
    ([2, 2, 2, 2, 2, 1, 1, 0, 0, 0], "possible"),
    ([2] * 7 + [0, 0, 0], "high"),
])
def test_epds_bands(answers, band):
    assert score_epds(answers).band == band


def test_epds_item10_triggers_crisis():
    r = score_epds([0] * 9 + [1])
    assert r.self_harm and CRISIS_RESPONSE in r.message


def test_epds_rejects_bad_input():
    with pytest.raises(ValueError):
        score_epds([0] * 9)
    with pytest.raises(ValueError):
        score_epds([4] + [0] * 9)


def test_low_mood_streak_suggests_epds():
    assert "EPDS" in mood_reply(1, [1, 2, 1])
    assert "EPDS" not in mood_reply(1, [1, 4, 1])


def test_telegram_html_is_escaped_and_bold():
    out = md_to_telegram_html("**Rest:** sleep <3 hours & eat\n* tip one")
    assert "<b>Rest:</b>" in out and "&lt;3" in out and "&amp;" in out and "• tip one" in out


# ---------------------------------------------------------------------------
# Privacy: nothing persistent, and wording that doesn't stigmatise
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("lang", ["en", "am", "fr"])
def test_crisis_message_names_no_psychiatric_hospital(lang):
    lowered = CRISIS_RESPONSES[lang].lower()
    for word in ("amanuel", "አማኑኤል", "mental", "psychiatr", "የአእምሮ"):
        assert word not in lowered


def test_epds_french_crisis_in_french():
    r = score_epds([0] * 9 + [2], "fr")
    assert r.self_harm and CRISIS_RESPONSES["fr"] in r.message


def test_memory_is_ram_only_hashed_and_expires(monkeypatch):
    from mamaspace import memory
    from mamaspace.config import settings

    memory.forget("tg:42")
    memory.remember("tg:42", "hello", "hi mama")
    assert memory.recent("tg:42")[-1]["content"] == "hi mama"
    # the raw chat id is never used as a key
    assert all("42" != k and "tg:42" not in k for k in memory._store)

    # expires after MEMORY_MINUTES of silence
    t = [1000.0]
    monkeypatch.setattr(memory.time, "monotonic", lambda: t[0])
    memory.remember("tg:7", "a", "b")
    t[0] += settings.memory_minutes * 60 + 1
    assert memory.recent("tg:7") == []

    memory.forget("tg:42")
    assert memory.recent("tg:42") == []


def test_memory_can_be_switched_off(monkeypatch):
    from mamaspace import memory
    from mamaspace.config import Settings

    monkeypatch.setattr(memory, "settings", Settings(memory_minutes=0))
    memory.remember("tg:9", "a", "b")
    assert memory.recent("tg:9") == []


# ---------------------------------------------------------------------------
# Greetings → language picker
# ---------------------------------------------------------------------------
from mamaspace.greetings import greeting_lang


@pytest.mark.parametrize("text,lang", [
    ("hi", "en"), ("Hello!", "en"), ("hey 👋", "en"), ("Good morning", "en"),
    ("ሰላም", "am"), ("ሰላም!", "am"), ("ሰላም ነሽ?", "am"), ("ጤና ይስጥልኝ", "am"), ("Selam", "am"), ("ሠላም", "am"),
    ("Bonjour", "fr"), ("salut !", "fr"), ("Coucou 🌸", "fr"),
])
def test_greeting_detected(text, lang):
    assert greeting_lang(text) == lang


@pytest.mark.parametrize("text", [
    "hi, I can't sleep", "ሰላም፣ በጣም ደክሞኛል", "bonjour je suis épuisée", "hi I want to die", "",
])
def test_longer_messages_are_not_greetings(text):
    assert greeting_lang(text) is None


# ---------------------------------------------------------------------------
# Telegram texts fit Telegram's limits (skipped where python-telegram-bot isn't installed)
# ---------------------------------------------------------------------------
def test_telegram_texts_fit_limits():
    tb = pytest.importorskip("mamaspace.telegram_bot")
    for lang, p in tb.PROFILE.items():
        assert len(p["name"]) <= 64, lang
        assert len(p["short"]) <= 120, lang
        assert len(p["about"]) <= 512, lang
    for lang, t in tb.T.items():
        for key, value in t.items():
            if key.startswith("cmd_"):
                assert 1 <= len(value) <= 256, (lang, key)
        assert len(t["welcome"]) <= 4096
        assert "MamaSpeace" in t["welcome"] and "የእናት ሰላም" in t["welcome"]
