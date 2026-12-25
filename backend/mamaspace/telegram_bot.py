"""MamaSpeace Telegram bot (English · Amharic · French).

Production: runs INSIDE the FastAPI server using a webhook. Telegram pushes each
message to https://<your-backend>/telegram/webhook, so no terminal has to stay open.
If the free Render instance is asleep, the request wakes it and Telegram retries
delivery automatically, so messages are not lost.

Privacy: nothing about a mother is saved. Her conversation lives in her Telegram chat.
Short context, her language choice and an in-progress EPDS are held in RAM only and
vanish on /forget or restart (see memory.py).

Local testing only:  python -m mamaspace.telegram_bot   (uses polling)
  Polling removes the webhook; restart the deployed server afterwards to restore it.
"""
from __future__ import annotations

import hashlib
import logging

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from . import chat, checkins, llm, memory
from .config import settings
from .formatting import md_to_telegram_html, strip_markdown
from .greetings import greeting_lang
from .safety import crisis_response, is_amharic, lang_or_default

log = logging.getLogger(__name__)

WEBHOOK_PATH = "/telegram/webhook"

# ---------------------------------------------------------------------------
# Every string the bot sends, in each language
# ---------------------------------------------------------------------------
T = {
    "en": {
        "welcome": """🌸 **Welcome to MamaSpeace** (የእናት ሰላም, "a mother's peace")

I'm a caring companion for mothers during pregnancy and after birth. Here you can:

💬 **Talk to me** about how you feel: type, or send a 🎙 voice note
🌤 **Check in** on your mood each day
📝 **Take the emotional wellbeing check (EPDS)**: 10 short questions health workers use to see if you need extra support
🆘 **Get help fast** with emergency numbers

🔒 I don't save anything about you.
_I'm an AI companion, not a doctor._

How are you feeling today, mama? 💕""",
        "privacy": """🔒 **Your privacy**

• **Nothing about you is saved.** No messages, voice notes, check-ins, names or phone numbers are stored in any database.
• **Your conversation stays in your Telegram chat.** You can delete it there at any time.
• **To follow the conversation, I briefly remember your last few messages** in temporary memory. They are erased after 30 minutes of quiet, when you send /forget, or when the service restarts.
• Your messages are sent to our AI provider (Groq) only so it can write a reply.""",
        "forgot": "🗑 Done. I've forgotten our conversation. To remove the messages from your phone too, delete this chat in Telegram. 💕",
        "btn_checkin": "🌤 Check-in",
        "btn_epds": "📝 Wellbeing check",
        "btn_help": "🆘 Help now",
        "placeholder": "Type or send a voice note",
        "choose_lang": "Choose your language:",
        "lang_set": "Language set to English. 💕",
        "mood_q": "How are you feeling today, mama?",
        "epds_intro": "📝 **Emotional wellbeing check (EPDS)**\n\n10 short questions about how you have felt in the past 7 days. Health workers around the world use this check, the Edinburgh Postnatal Depression Scale (EPDS), to see whether a mother needs extra support after birth. It is a screening, not a diagnosis.",
        "epds_restart": "Please start again with /epds",
        "score": "Your score",
        "voice_long": "🎙 Please keep voice notes under 3 minutes.",
        "voice_fail": "🎙 Sorry, I couldn't hear that clearly. Could you try again or type it?",
        "voice_empty": "🎙 I couldn't hear any words. Could you try again?",
        "cmd_start": "Welcome", "cmd_checkin": "Mood check-in", "cmd_epds": "Emotional wellbeing check (EPDS)",
        "cmd_help": "Emergency help", "cmd_language": "Language", "cmd_privacy": "Your privacy",
        "cmd_forget": "Forget our chat",
    },
    "am": {
        "welcome": """🌸 **እንኳን ወደ «የእናት ሰላም» በደህና መጣሽ** (MamaSpeace)

በእርግዝና ጊዜና ከወሊድ በኋላ ለእናቶች የምቆም አጋዥ ነኝ። እዚህ፦

💬 **ስሜትሽን አጫውቺኝ**፦ ጻፊ ወይም 🎙 በድምፅ ላኪ
🌤 **የዕለት ስሜትሽን ተከታተዪ**
📝 **የስሜት ጤንነት መጠይቅ (EPDS) ሙዪ**፦ ተጨማሪ ድጋፍ ያስፈልግሽ እንደሆነ የጤና ባለሙያዎች የሚጠቀሙበት 10 አጫጭር ጥያቄዎች
🆘 **ፈጣን እርዳታ አግኚ**፦ የአደጋ ጊዜ ስልኮች

🔒 ስለ አንቺ ምንም ነገር አላስቀምጥም።
_እኔ ሐኪም ሳልሆን የAI ረዳት ነኝ።_

እናቴ፣ ዛሬ እንዴት ነሽ? 💕""",
        "privacy": """🔒 **ግላዊነትሽ**

• **ስለ አንቺ ምንም አይቀመጥም።** መልእክቶች፣ የድምፅ መልእክቶች፣ ክትትሎች፣ ስም ወይም ስልክ ቁጥር በየትኛውም የመረጃ ቋት ውስጥ አይቀመጡም።
• **ውይይታችን በቴሌግራም ቻትሽ ውስጥ ብቻ ይቀራል።** በማንኛውም ጊዜ እዚያ ማጥፋት ትችያለሽ።
• **ውይይቱን ለመከታተል የመጨረሻ መልእክቶችሽን ለአጭር ጊዜ አስታውሳለሁ።** ከ30 ደቂቃ ዝምታ በኋላ፣ /forget ስትልኪ ወይም አገልግሎቱ እንደገና ሲጀምር ይጠፋሉ።
• መልእክቶችሽ መልስ እንዲጻፍ ብቻ ወደ AI አገልግሎት ሰጪያችን (Groq) ይላካሉ።""",
        "forgot": "🗑 ተጠናቋል። ውይይታችንን ረስቻለሁ። መልእክቶቹን ከስልክሽም ለማጥፋት ይህንን ቻት በቴሌግራም አጥፊው። 💕",
        "btn_checkin": "🌤 ስሜቴ",
        "btn_epds": "📝 የስሜት መጠይቅ",
        "btn_help": "🆘 አስቸኳይ እርዳታ",
        "placeholder": "ይጻፉ ወይም በድምፅ ይላኩ",
        "choose_lang": "ቋንቋ ምረጪ፦",
        "lang_set": "ቋንቋ ወደ አማርኛ ተቀይሯል። 💕",
        "mood_q": "እናቴ፣ ዛሬ እንዴት ነሽ? ምን ይሰማሻል?",
        "epds_intro": "📝 **የስሜት ጤንነት መጠይቅ (EPDS)**\n\nባለፉት 7 ቀናት ስለተሰማሽ ስሜት 10 አጫጭር ጥያቄዎች። በዓለም ዙሪያ ያሉ የጤና ባለሙያዎች አንዲት እናት ከወሊድ በኋላ ተጨማሪ ድጋፍ ያስፈልጋት እንደሆነ ለማወቅ ይህንን መጠይቅ (የኤድንበርግ መጠይቅ፣ EPDS) ይጠቀማሉ። የቅድመ ምርመራ መጠይቅ እንጂ የሕክምና ምርመራ አይደለም።",
        "epds_restart": "እባክሽ በ /epds እንደገና ጀምሪ",
        "score": "ውጤትሽ",
        "voice_long": "🎙 እባክሽ የድምፅ መልእክቱ ከ3 ደቂቃ ያነሰ ይሁን።",
        "voice_fail": "🎙 ይቅርታ፣ በደንብ አልሰማሁትም። እንደገና ብትሞክሪ ወይም ብትጽፊው?",
        "voice_empty": "🎙 ምንም ቃል አልሰማሁም። እንደገና ሞክሪ?",
        "cmd_start": "እንኳን ደህና መጣሽ", "cmd_checkin": "የስሜት ክትትል", "cmd_epds": "የስሜት ጤንነት መጠይቅ (EPDS)",
        "cmd_help": "አስቸኳይ እርዳታ", "cmd_language": "ቋንቋ", "cmd_privacy": "ግላዊነትሽ",
        "cmd_forget": "ውይይታችንን እርሺ",
    },
    "fr": {
        "welcome": """🌸 **Bienvenue sur MamaSpeace** (የእናት ሰላም, « la paix d'une mère »)

Je suis une compagne bienveillante pour les mamans pendant la grossesse et après la naissance. Ici, vous pouvez :

💬 **Me parler** de ce que vous ressentez : écrivez, ou envoyez un 🎙 message vocal
🌤 **Suivre votre humeur** chaque jour
📝 **Faire le questionnaire de bien-être émotionnel (EPDS)** : 10 questions courtes utilisées par les soignants pour savoir si vous avez besoin d'un soutien supplémentaire
🆘 **Obtenir de l'aide vite** avec les numéros d'urgence

🔒 Je n'enregistre rien sur vous.
_Je suis une compagne IA, pas un médecin._

Comment vous sentez-vous aujourd'hui, maman ? 💕""",
        "privacy": """🔒 **Votre vie privée**

• **Rien sur vous n'est enregistré.** Aucun message, message vocal, check-in, nom ou numéro de téléphone n'est conservé dans une base de données.
• **Notre conversation reste dans votre discussion Telegram.** Vous pouvez la supprimer à tout moment.
• **Pour suivre la conversation, je garde brièvement vos derniers messages** en mémoire temporaire. Ils sont effacés après 30 minutes de silence, quand vous envoyez /forget, ou au redémarrage du service.
• Vos messages sont envoyés à notre fournisseur d'IA (Groq) uniquement pour rédiger une réponse.""",
        "forgot": "🗑 C'est fait. J'ai oublié notre conversation. Pour effacer aussi les messages de votre téléphone, supprimez cette discussion dans Telegram. 💕",
        "btn_checkin": "🌤 Mon humeur",
        "btn_epds": "📝 Bien-être",
        "btn_help": "🆘 Aide urgente",
        "placeholder": "Écrivez ou envoyez un vocal",
        "choose_lang": "Choisissez votre langue :",
        "lang_set": "Langue réglée sur le français. 💕",
        "mood_q": "Comment vous sentez-vous aujourd'hui, maman ?",
        "epds_intro": "📝 **Questionnaire de bien-être émotionnel (EPDS)**\n\n10 questions courtes sur ce que vous avez ressenti ces 7 derniers jours. Les soignants du monde entier utilisent ce questionnaire, l'échelle d'Édimbourg (EPDS), pour savoir si une maman a besoin d'un soutien supplémentaire après la naissance. C'est un dépistage, pas un diagnostic.",
        "epds_restart": "Merci de recommencer avec /epds",
        "score": "Votre score",
        "voice_long": "🎙 Merci de garder les messages vocaux sous 3 minutes.",
        "voice_fail": "🎙 Désolée, je n'ai pas bien entendu. Pouvez-vous réessayer ou l'écrire ?",
        "voice_empty": "🎙 Je n'ai entendu aucun mot. Pouvez-vous réessayer ?",
        "cmd_start": "Bienvenue", "cmd_checkin": "Mon humeur", "cmd_epds": "Questionnaire de bien-être (EPDS)",
        "cmd_help": "Aide urgente", "cmd_language": "Langue", "cmd_privacy": "Vie privée",
        "cmd_forget": "Oublier notre conversation",
    },
}

LANG_NAMES = {"en": "English", "am": "አማርኛ", "fr": "Français"}

PICKER_TEXT = """🌸 **MamaSpeace · የእናት ሰላም** 🌸

Welcome · እንኳን በደህና መጣሽ · Bienvenue

Choose your language · ቋንቋ ምረጪ · Choisissez votre langue 👇"""

# Shown in Telegram itself: the bot's name, the line under it, and the text in an empty chat.
PROFILE = {
    "en": {
        "name": "MamaSpeace",
        "short": "A caring companion for mothers in pregnancy and after birth. Nothing about you is saved.",
        "about": """🌸 MamaSpeace (የእናት ሰላም, "a mother's peace")

Gentle support for mothers in pregnancy and after birth, in English, Amharic and French: talk or send voice notes, check in on your mood, take the emotional wellbeing check (EPDS), and find emergency numbers fast.

🔒 Nothing about you is saved. I'm an AI companion, not a doctor.

Tap Start to begin 👇""",
    },
    "am": {
        "name": "የእናት ሰላም · MamaSpeace",
        "short": "በእርግዝናና ከወሊድ በኋላ ለእናቶች የሚሆን አጋዥ። ስለ አንቺ ምንም አይቀመጥም።",
        "about": """🌸 የእናት ሰላም (MamaSpeace)

በእርግዝናና ከወሊድ በኋላ ለእናቶች በአማርኛ፣ በእንግሊዝኛና በፈረንሳይኛ የሚሆን ድጋፍ፦ ጻፊ ወይም በድምፅ ላኪ፣ ስሜትሽን ተከታተዪ፣ የስሜት ጤንነት መጠይቅ (EPDS) ሙዪ፣ የአደጋ ጊዜ ስልኮችን በፍጥነት አግኚ።

🔒 ስለ አንቺ ምንም አይቀመጥም። እኔ ሐኪም ሳልሆን የAI ረዳት ነኝ።

ለመጀመር «Start» የሚለውን ተጫኚ 👇""",
    },
    "fr": {
        "name": "MamaSpeace",
        "short": "Une compagne bienveillante pour les mamans, pendant la grossesse et après. Rien sur vous n'est enregistré.",
        "about": """🌸 MamaSpeace (የእናት ሰላም, « la paix d'une mère »)

Un soutien doux pour les mamans pendant la grossesse et après la naissance, en français, en anglais et en amharique : parlez ou envoyez des vocaux, suivez votre humeur, faites le questionnaire de bien-être (EPDS) et trouvez vite les numéros d'urgence.

🔒 Rien sur vous n'est enregistré. Je suis une compagne IA, pas un médecin.

Touchez Démarrer pour commencer 👇""",
    },
}

PICKER = InlineKeyboardMarkup([[InlineKeyboardButton(name, callback_data=f"lang:{code}")] for code, name in LANG_NAMES.items()])

_BUTTONS = {key: {T[l][key] for l in T} for key in ("btn_checkin", "btn_epds", "btn_help")}
_BUTTONS["btn_epds"] |= {"📝 EPDS check", "📝 መጠይቅ", "📝 Test EPDS"}  # labels from earlier versions


def keyboard(lang: str) -> ReplyKeyboardMarkup:
    """Persistent keyboard: big, labelled buttons help mothers with low digital literacy."""
    t = T[lang]
    return ReplyKeyboardMarkup(
        [[KeyboardButton(t["btn_checkin"]), KeyboardButton(t["btn_epds"])], [KeyboardButton(t["btn_help"])]],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder=t["placeholder"],
    )


def webhook_secret() -> str:
    """Telegram sends this back in a header so we can reject fake requests."""
    if settings.telegram_webhook_secret:
        return settings.telegram_webhook_secret
    return hashlib.sha256(f"mamaspace:{settings.telegram_token}".encode()).hexdigest()[:48]


def _session(update: Update) -> str:
    return f"tg:{update.effective_chat.id}"


def _lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
    """Her chosen language (RAM only), else her Telegram app language."""
    if context.user_data.get("lang") in T:
        return context.user_data["lang"]
    code = ((update.effective_user and update.effective_user.language_code) or "")[:2]
    return code if code in T else "en"


async def send(update: Update, text: str, **kwargs) -> None:
    """Send Markdown-ish text as Telegram HTML, falling back to plain text."""
    msg = update.effective_message
    try:
        await msg.reply_text(md_to_telegram_html(text), parse_mode=ParseMode.HTML, **kwargs)
    except BadRequest:
        log.warning("HTML rejected by Telegram, sending plain text")
        await msg.reply_text(strip_markdown(text), **kwargs)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
async def show_picker(update: Update) -> None:
    await send(update, PICKER_TEXT, reply_markup=PICKER)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """First contact: let her choose a language, then show a short intro in it."""
    if context.user_data.get("lang") in T:
        lang = context.user_data["lang"]
        await send(update, T[lang]["welcome"], reply_markup=keyboard(lang))
    else:
        await show_picker(update)


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = _lang(update, context)
    await send(update, crisis_response(lang), reply_markup=keyboard(lang))


async def privacy_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send(update, T[_lang(update, context)]["privacy"])


async def forget_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = _lang(update, context)
    memory.forget(_session(update))
    context.user_data.clear()
    await send(update, T[lang]["forgot"])


async def language_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(name, callback_data=f"lang:{code}") for code, name in LANG_NAMES.items()]])
    await update.effective_message.reply_text(T[_lang(update, context)]["choose_lang"], reply_markup=kb)


async def checkin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = _lang(update, context)
    labels = checkins.MOOD_LABELS[lang]
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(e, callback_data=f"mood:{k}") for k, e in checkins.MOOD_EMOJI.items()],
                               [InlineKeyboardButton(f"{labels[1]} … {labels[5]}", callback_data="noop")]])
    await update.effective_message.reply_text(f"🌤 {T[lang]['mood_q']}", reply_markup=kb)


def _epds_keyboard(lang: str, n: int) -> tuple[str, InlineKeyboardMarkup]:
    data = checkins.questions(lang)
    q = data["questions"][n]
    header = f"📝 {n + 1}/10\n{data['intro']}\n\n<b>{q['text']}</b>" if n == 0 else f"📝 {n + 1}/10\n\n<b>{q['text']}</b>"
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(o["label"], callback_data=f"epds:{n}:{o['score']}")] for o in q["options"]])
    return header, kb


async def epds_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = _lang(update, context)
    context.user_data["epds"] = []
    await send(update, T[lang]["epds_intro"])
    text, kb = _epds_keyboard(lang, 0)
    await update.effective_message.reply_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)


# ---------------------------------------------------------------------------
# Inline button callbacks
# ---------------------------------------------------------------------------
async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data.startswith("lang:"):
        lang = lang_or_default(data.split(":")[1])
        context.user_data["lang"] = lang
        await query.edit_message_text(T[lang]["lang_set"])
        await send(update, T[lang]["welcome"], reply_markup=keyboard(lang))
        return

    lang = _lang(update, context)

    if data.startswith("mood:"):
        mood = int(data.split(":")[1])
        # Kept in temporary memory only (lost on restart), just for the gentle low-mood nudge.
        moods = ([mood] + context.user_data.get("moods", []))[:3]
        context.user_data["moods"] = moods
        await query.edit_message_text(f"{checkins.MOOD_EMOJI[mood]} {checkins.MOOD_LABELS[lang][mood]}")
        await send(update, checkins.mood_reply(mood, moods, lang))

    elif data.startswith("epds:"):
        _, n, score = data.split(":")
        n, score = int(n), int(score)
        answers: list[int] = context.user_data.setdefault("epds", [])
        if n != len(answers):  # stale button (e.g. double tap or server restart)
            if n == 0:
                answers.clear()
            else:
                await query.edit_message_text(T[lang]["epds_restart"])
                return
        answers.append(score)
        if len(answers) < 10:
            text, kb = _epds_keyboard(lang, len(answers))
            await query.edit_message_text(text, reply_markup=kb, parse_mode=ParseMode.HTML)
            return
        result = checkins.score_epds(answers, lang)
        context.user_data.pop("epds", None)  # answers are not kept
        await query.edit_message_text(f"📝 {T[lang]['score']}: {result.total}/30")
        await send(update, result.message, reply_markup=keyboard(lang))


# ---------------------------------------------------------------------------
# Messages: text and voice
# ---------------------------------------------------------------------------
async def _reply_to(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str):
    await update.effective_chat.send_action(ChatAction.TYPING)
    if "lang" not in context.user_data and is_amharic(text):
        context.user_data["lang"] = "am"
    lang = _lang(update, context)
    session = _session(update)
    replied = update.effective_message.reply_to_message
    if replied and replied.from_user and replied.from_user.is_bot and (replied.text or replied.caption):
        # She replied to one of our messages: use it as context, read from her own chat.
        quoted = (replied.text or replied.caption)[:2000]
        history = memory.recent(session)
        if not any(h["content"] == quoted for h in history):
            history = history + [{"role": "assistant", "content": quoted}]
        result = await chat.respond(session, text, history=history, lang=lang)
        memory.remember(session, text, result.reply)
    else:
        result = await chat.respond(session, text, lang=lang)
    await send(update, result.reply)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.effective_message.text or ""
    if text in _BUTTONS["btn_checkin"]:
        return await checkin_cmd(update, context)
    if text in _BUTTONS["btn_epds"]:
        return await epds_cmd(update, context)
    if text in _BUTTONS["btn_help"]:
        return await help_cmd(update, context)

    greeted_in = greeting_lang(text)
    if greeted_in:
        chosen = context.user_data.get("lang")
        if chosen not in T or (greeted_in != chosen and greeted_in != "en"):
            # New here, or greeting in a different language: let her pick.
            return await show_picker(update)
        if not memory.recent(_session(update)):
            # Chosen language, fresh conversation: a short intro, not an AI reply.
            return await send(update, T[chosen]["welcome"], reply_markup=keyboard(chosen))
    await _reply_to(update, context, text)


async def on_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = _lang(update, context)
    msg = update.effective_message
    media = msg.voice or msg.audio
    if media.duration and media.duration > 180:
        await send(update, T[lang]["voice_long"])
        return
    await update.effective_chat.send_action(ChatAction.TYPING)
    try:
        tg_file = await media.get_file()
        audio = bytes(await tg_file.download_as_bytearray())  # held in RAM only, never saved
        text = await llm.transcribe(audio, "voice.ogg")
    except Exception:
        log.exception("Transcription failed")
        await send(update, T[lang]["voice_fail"])
        return
    if not text:
        await send(update, T[lang]["voice_empty"])
        return
    await send(update, f"🎙 _{text}_")
    await _reply_to(update, context, text)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.error("Telegram handler error", exc_info=context.error)


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------
def build_application(webhook: bool = True) -> Application:
    builder = ApplicationBuilder().token(settings.telegram_token).concurrent_updates(True)
    if webhook:
        builder = builder.updater(None)  # updates arrive through FastAPI instead
    app = builder.build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("checkin", checkin_cmd))
    app.add_handler(CommandHandler("epds", epds_cmd))
    app.add_handler(CommandHandler("forget", forget_cmd))
    app.add_handler(CommandHandler("privacy", privacy_cmd))
    app.add_handler(CommandHandler("language", language_cmd))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, on_voice))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
    return app


async def set_commands(app: Application) -> None:
    """Command menu in each language: Telegram shows the one matching her phone's language."""
    names = ("start", "checkin", "epds", "help", "language", "privacy", "forget")
    for lang in T:
        cmds = [(n, T[lang][f"cmd_{n}"]) for n in names]
        if lang == "en":
            await app.bot.set_my_commands(cmds)  # default
        await app.bot.set_my_commands(cmds, language_code=lang)
    await set_profile(app)


async def set_profile(app: Application) -> None:
    """Bot name and descriptions in each language (Telegram picks the one matching her phone).
    Telegram rate-limits name changes, so only send what actually changed."""
    bot = app.bot
    for lang, p in PROFILE.items():
        for code in ([None, lang] if lang == "en" else [lang]):  # None = default for all other languages
            kw = {"language_code": code} if code else {}
            try:
                if (await bot.get_my_name(**kw)).name != p["name"]:
                    await bot.set_my_name(p["name"], **kw)
                if (await bot.get_my_short_description(**kw)).short_description != p["short"]:
                    await bot.set_my_short_description(p["short"], **kw)
                if (await bot.get_my_description(**kw)).description != p["about"]:
                    await bot.set_my_description(p["about"], **kw)
            except Exception as exc:  # never block startup on profile cosmetics
                log.warning("Could not update bot profile (%s): %s", code or "default", exc)


if __name__ == "__main__":  # local development: polling mode
    from . import db, rag

    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its request logs include the bot token
    if not settings.telegram_token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is missing")

    async def _init(app: Application):
        await db.open_pool()
        await rag.warm_up()
        await set_commands(app)

    async def _shutdown(app: Application):
        await db.close_pool()

    application = build_application(webhook=False)
    application.post_init = _init
    application.post_shutdown = _shutdown
    log.info("Polling locally (Ctrl+C to stop)…")
    application.run_polling(allowed_updates=Update.ALL_TYPES)
