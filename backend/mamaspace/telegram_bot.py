"""MamaSpace Telegram bot (English · Amharic · French).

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
from .safety import crisis_response, is_amharic, lang_or_default

log = logging.getLogger(__name__)

WEBHOOK_PATH = "/telegram/webhook"

# ---------------------------------------------------------------------------
# Every string the bot sends, in each language
# ---------------------------------------------------------------------------
T = {
    "en": {
        "welcome": """🌸 **Welcome to MamaSpace!** 🌸

I'm here for you through pregnancy and after birth. Write to me, or send a 🎙 voice note.

🌤 /checkin: a 10-second mood check-in
📝 /epds: the 2-minute EPDS depression check
🆘 /help: emergency numbers
🌐 /language: English · አማርኛ · Français
🔒 /privacy: how your privacy is protected
🗑 /forget: make me forget our conversation

🔒 **I don't save anything about you.** Your conversation stays in your own Telegram chat.

_I'm an AI companion, not a doctor._ 💕""",
        "privacy": """🔒 **Your privacy**

• **Nothing about you is saved.** No messages, voice notes, check-ins, names or phone numbers are stored in any database.
• **Your conversation stays in your Telegram chat.** You can delete it there at any time.
• **To follow the conversation, I briefly remember your last few messages** in temporary memory. They are erased after 30 minutes of quiet, when you send /forget, or when the service restarts.
• Your messages are sent to our AI provider (Groq) only so it can write a reply.""",
        "forgot": "🗑 Done. I've forgotten our conversation. To remove the messages from your phone too, delete this chat in Telegram. 💕",
        "btn_checkin": "🌤 Check-in",
        "btn_epds": "📝 EPDS check",
        "btn_help": "🆘 Help now",
        "placeholder": "Type or send a voice note",
        "choose_lang": "Choose your language:",
        "lang_set": "Language set to English. 💕",
        "mood_q": "How are you feeling today, mama?",
        "epds_intro": "This is the Edinburgh Postnatal Depression Scale, used by health workers worldwide. 10 quick questions.",
        "epds_restart": "Please start again with /epds",
        "score": "Your score",
        "voice_long": "🎙 Please keep voice notes under 3 minutes.",
        "voice_fail": "🎙 Sorry, I couldn't hear that clearly. Could you try again or type it?",
        "voice_empty": "🎙 I couldn't hear any words. Could you try again?",
        "cmd_start": "Welcome", "cmd_checkin": "Mood check-in", "cmd_epds": "Depression check (EPDS)",
        "cmd_help": "Emergency help", "cmd_language": "Language", "cmd_privacy": "Your privacy",
        "cmd_forget": "Forget our chat",
    },
    "am": {
        "welcome": """🌸 **እንኳን ወደ ማማስፔስ በደህና መጣሽ!** 🌸

በእርግዝናና ከወሊድ በኋላ ከጎንሽ ነኝ። ጻፊልኝ፤ ወይም 🎙 በድምፅ ላኪልኝ።

🌤 /checkin: የ10 ሰከንድ የስሜት ክትትል
📝 /epds: የ2 ደቂቃ የድብርት መጠይቅ (EPDS)
🆘 /help: የአደጋ ጊዜ ስልኮች
🌐 /language: English · አማርኛ · Français
🔒 /privacy: ግላዊነትሽ እንዴት እንደሚጠበቅ
🗑 /forget: ውይይታችንን እንድረሳ

🔒 **ስለ አንቺ ምንም ነገር አላስቀምጥም።** ውይይታችን በራስሽ ቴሌግራም ውስጥ ብቻ ይቀራል።

_እኔ ሐኪም ሳልሆን የAI ረዳት ነኝ።_ 💕""",
        "privacy": """🔒 **ግላዊነትሽ**

• **ስለ አንቺ ምንም አይቀመጥም።** መልእክቶች፣ የድምፅ መልእክቶች፣ ክትትሎች፣ ስም ወይም ስልክ ቁጥር በየትኛውም የመረጃ ቋት ውስጥ አይቀመጡም።
• **ውይይታችን በቴሌግራም ቻትሽ ውስጥ ብቻ ይቀራል።** በማንኛውም ጊዜ እዚያ ማጥፋት ትችያለሽ።
• **ውይይቱን ለመከታተል የመጨረሻ መልእክቶችሽን ለአጭር ጊዜ አስታውሳለሁ።** ከ30 ደቂቃ ዝምታ በኋላ፣ /forget ስትልኪ ወይም አገልግሎቱ እንደገና ሲጀምር ይጠፋሉ።
• መልእክቶችሽ መልስ እንዲጻፍ ብቻ ወደ AI አገልግሎት ሰጪያችን (Groq) ይላካሉ።""",
        "forgot": "🗑 ተጠናቋል። ውይይታችንን ረስቻለሁ። መልእክቶቹን ከስልክሽም ለማጥፋት ይህንን ቻት በቴሌግራም አጥፊው። 💕",
        "btn_checkin": "🌤 ስሜቴ",
        "btn_epds": "📝 መጠይቅ",
        "btn_help": "🆘 አስቸኳይ እርዳታ",
        "placeholder": "ይጻፉ ወይም በድምፅ ይላኩ",
        "choose_lang": "ቋንቋ ምረጪ፦",
        "lang_set": "ቋንቋ ወደ አማርኛ ተቀይሯል። 💕",
        "mood_q": "እናቴ፣ ዛሬ እንዴት ነሽ? ምን ይሰማሻል?",
        "epds_intro": "ይህ በዓለም ዙሪያ የጤና ባለሙያዎች የሚጠቀሙበት የኤድንበርግ የድህረ ወሊድ ድብርት መጠይቅ ነው። 10 አጫጭር ጥያቄዎች።",
        "epds_restart": "እባክሽ በ /epds እንደገና ጀምሪ",
        "score": "ውጤትሽ",
        "voice_long": "🎙 እባክሽ የድምፅ መልእክቱ ከ3 ደቂቃ ያነሰ ይሁን።",
        "voice_fail": "🎙 ይቅርታ፣ በደንብ አልሰማሁትም። እንደገና ብትሞክሪ ወይም ብትጽፊው?",
        "voice_empty": "🎙 ምንም ቃል አልሰማሁም። እንደገና ሞክሪ?",
        "cmd_start": "እንኳን ደህና መጣሽ", "cmd_checkin": "የስሜት ክትትል", "cmd_epds": "የድብርት መጠይቅ (EPDS)",
        "cmd_help": "አስቸኳይ እርዳታ", "cmd_language": "ቋንቋ", "cmd_privacy": "ግላዊነትሽ",
        "cmd_forget": "ውይይታችንን እርሺ",
    },
    "fr": {
        "welcome": """🌸 **Bienvenue sur MamaSpace !** 🌸

Je suis là pour vous pendant la grossesse et après la naissance. Écrivez-moi, ou envoyez un 🎙 message vocal.

🌤 /checkin : comment vous sentez-vous (10 secondes)
📝 /epds : le questionnaire EPDS de dépression (2 minutes)
🆘 /help : numéros d'urgence
🌐 /language : English · አማርኛ · Français
🔒 /privacy : comment votre vie privée est protégée
🗑 /forget : me faire oublier notre conversation

🔒 **Je n'enregistre rien sur vous.** Notre conversation reste dans votre propre discussion Telegram.

_Je suis une compagne IA, pas un médecin._ 💕""",
        "privacy": """🔒 **Votre vie privée**

• **Rien sur vous n'est enregistré.** Aucun message, message vocal, check-in, nom ou numéro de téléphone n'est conservé dans une base de données.
• **Notre conversation reste dans votre discussion Telegram.** Vous pouvez la supprimer à tout moment.
• **Pour suivre la conversation, je garde brièvement vos derniers messages** en mémoire temporaire. Ils sont effacés après 30 minutes de silence, quand vous envoyez /forget, ou au redémarrage du service.
• Vos messages sont envoyés à notre fournisseur d'IA (Groq) uniquement pour rédiger une réponse.""",
        "forgot": "🗑 C'est fait. J'ai oublié notre conversation. Pour effacer aussi les messages de votre téléphone, supprimez cette discussion dans Telegram. 💕",
        "btn_checkin": "🌤 Mon humeur",
        "btn_epds": "📝 Test EPDS",
        "btn_help": "🆘 Aide urgente",
        "placeholder": "Écrivez ou envoyez un vocal",
        "choose_lang": "Choisissez votre langue :",
        "lang_set": "Langue réglée sur le français. 💕",
        "mood_q": "Comment vous sentez-vous aujourd'hui, maman ?",
        "epds_intro": "Voici l'Échelle de dépression postnatale d'Édimbourg (EPDS), utilisée par les professionnels de santé dans le monde entier. 10 questions rapides.",
        "epds_restart": "Merci de recommencer avec /epds",
        "score": "Votre score",
        "voice_long": "🎙 Merci de garder les messages vocaux sous 3 minutes.",
        "voice_fail": "🎙 Désolée, je n'ai pas bien entendu. Pouvez-vous réessayer ou l'écrire ?",
        "voice_empty": "🎙 Je n'ai entendu aucun mot. Pouvez-vous réessayer ?",
        "cmd_start": "Bienvenue", "cmd_checkin": "Mon humeur", "cmd_epds": "Questionnaire EPDS",
        "cmd_help": "Aide urgente", "cmd_language": "Langue", "cmd_privacy": "Vie privée",
        "cmd_forget": "Oublier notre conversation",
    },
}

LANG_NAMES = {"en": "English", "am": "አማርኛ", "fr": "Français"}
_BUTTONS = {key: {T[l][key] for l in T} for key in ("btn_checkin", "btn_epds", "btn_help")}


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
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = _lang(update, context)
    await send(update, T[lang]["welcome"], reply_markup=keyboard(lang))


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
    await update.effective_message.reply_text(T[lang]["epds_intro"])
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


if __name__ == "__main__":  # local development: polling mode
    from . import db, rag

    logging.basicConfig(level=logging.INFO)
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
