# 🤱 MamaSpeace AI: A Guardrailed GenAI RAG for Maternal Mental Wellbeing

Built with deep personal passion and clinical rigor to provide safe, empathetic and immediate support for mothers navigating postpartum mental health challenges.

## 🌸 The mission
The postpartum period can be incredibly isolating. As a mother who has personally experienced postpartum anxiety, I built MamaSpeace to bridge the gap between clinical mental health resources and a mother's immediate need for empathetic support.

While it is designed for maternal mental health, the architecture is directly applicable to supporting vulnerable young women and adolescent mothers in the Global South, in line with organizations scaling safe, AI-augmented behavioral interventions.

**Accessibility first:** MamaSpeace runs on **the web and on Telegram**. Mothers can **type or send voice notes** in **Amharic, English or French**, and the whole experience (menus, check-ins, crisis help) switches to the language they choose.

**Privacy first:** MamaSpeace **saves nothing about mothers**. Conversations and check-ins stay on the mother's own phone (web) or in her own Telegram chat.

---

## ✨ What's new in v2

| | v1 | v2 |
| :-- | :-- | :-- |
| Telegram bot | Polling from a terminal (died when the terminal closed) | **Webhook inside the API server**: always on, no terminal |
| Web app | Streamlit | **Next.js 15 + Tailwind 4**, mobile-first, tibeb-inspired design |
| Languages | English + Amharic (mixed) | **English · አማርኛ · Français**: one picker switches the UI, AI replies, EPDS and crisis messages |
| Backend | Logic copied in two files | **One FastAPI service** shared by web and Telegram |
| LLM | `llama-3.3-70b-versatile` (**retired by Groq on 16 Aug 2026**) | `openai/gpt-oss-120b` (Groq's recommended replacement), configurable |
| Embeddings | torch + sentence-transformers (~1 GB RAM) | **FastEmbed (ONNX)**: same model and same vectors, ~150 MB, fits Render free tier |
| Memory | None | Follows the conversation **without storing it**: the web sends recent turns from her phone; Telegram keeps them in RAM for 30 min only |
| Voice | None | 🎙 Voice notes on Telegram and the web (Groq Whisper) |
| Check-ins | None | 🌤 Daily mood tracker + 📝 **EPDS** (Edinburgh Postnatal Depression Scale) |
| Crisis numbers | 908 / 991 | **907 (ambulance) / 991 (police)**, with tap-to-call buttons, and no named psychiatric hospital |
| Secrets | DB password in `ingest.py` | All secrets from environment variables |

## 🛡️ Safety and guardrails (core feature)
When dealing with vulnerable users, AI safety is the foundation, not an afterthought.

- **Two-layer crisis escalation.**
  1. *Deterministic:* English, French and Amharic phrase matching. Amharic spelling variants (ሕ/ህ, ፃ/ጻ, ሠ/ሰ …) are treated as the same letter, and French accents and apostrophes don't matter. No LLM involved. All three languages are always checked, whatever language she chose.
  2. *Semantic:* a fast model also flags risk phrased in ways the list misses ("everyone would be better off without me").
  If either fires, the LLM answer is skipped and a hardcoded crisis message in her language, with Ethiopian emergency numbers, is sent. Voice notes are checked after transcription.
- **Non-stigmatising language:** mothers are exhausted and need care. The crisis message, help page and AI prompt describe postpartum distress as common and not her fault, and never refer her to a named psychiatric hospital. They point to the nearest hospital, health center, midwife or doctor.
- **EPDS item 10 (self-harm)**: any answer other than "Never" triggers the crisis message.
- **Medical advice blockade:** the bot never diagnoses, prescribes or doses medication (including breastfeeding safety), and it redirects mothers to a health worker.
- **Clinical RAG:** answers are grounded in NHS, March of Dimes, Cleveland Clinic and Hackensack Meridian Health guidance, and the sources are shown under each web reply.
- **Static help page:** `/help` works with no backend and no AI, even on bad internet.
- **Privacy: nothing about mothers is saved on the server.**
  - The database holds only the medical guidelines; the server never writes messages, check-ins or ids to it.
  - **Web:** the conversation, mood history and EPDS scores live in the browser on her phone (`localStorage`). Each message carries the last 6 turns so the AI can follow along. "Delete from this phone" erases everything, and a note reminds mothers on shared phones to use it.
  - **Telegram:** the conversation lives in her Telegram chat. To follow along, the bot keeps her last few messages in RAM only, under a one-way hash of her chat id, and wipes them after 30 minutes of quiet, on `/forget` or on restart (`MEMORY_MINUTES=0` turns this off). Replying to one of the bot's messages also gives it context, read straight from her chat. `/privacy` explains this in her language.
  - Message text is never logged. Messages are sent to Groq only to generate the reply, so check Groq's data-retention terms before launch.
- **Tests:** `backend/tests` covers crisis detection, EPDS scoring and Telegram formatting, and runs on every push (GitHub Actions).

## 🏗️ Architecture

```mermaid
flowchart LR
  W[Next.js web app<br/>Vercel] -- HTTPS --> API
  T[Telegram] -- webhook --> API
  subgraph API[FastAPI on Render]
    S[1. Keyword safety check] --> G[2. LLM triage<br/>gpt-oss-20b]
    G --> R[3. Retrieve guidelines<br/>FastEmbed + pgvector]
    R --> L[4. Answer with memory<br/>gpt-oss-120b]
  end
  API -- read only --> DB[(Neon Postgres<br/>clinical guidelines only)]
  API --> Groq[Groq: LLMs + Whisper]
```

```
backend/                FastAPI + Telegram bot (Python 3.11)
  main.py               API routes and Telegram webhook
  mamaspace/
    safety.py           crisis phrases + crisis messages (EN · AM · FR): the ONLY copy
    chat.py             the shared pipeline: safety → triage → RAG → answer
    memory.py           short-lived RAM context for Telegram (never saved)
    llm.py              Groq prompts, triage, Whisper
    rag.py              pgvector search with FastEmbed
    checkins.py         mood check-ins and EPDS
    telegram_bot.py     commands, buttons, voice notes
  ingest.py             build the knowledge base from PDFs (run locally)
  tests/                safety tests
frontend/               Next.js 15 (App Router) + Tailwind 4
  app/                  / (home), /chat, /check-in, /help
  lib/i18n.ts           every UI string in English, Amharic and French
  lib/local.ts          on-device storage (chat, check-ins) + "Delete from this phone"
render.yaml             one-click backend deploy
```

## 🚀 Run locally

**Prerequisites:** Python 3.11, Node 20+, a Neon (or local) Postgres with `pgvector`, a Groq API key and a Telegram bot token from @BotFather.

```bash
git clone https://github.com/hanna-tes/MamaSpeace-AI.git
cd MamaSpeace-AI

# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # fill in DATABASE_URL, GROQ_API_KEY, TELEGRAM_BOT_TOKEN
pytest -q                     # safety tests
uvicorn main:app --reload --port 8000

# 2. Frontend (new terminal)
cd frontend
cp .env.example .env.local    # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev                   # http://localhost:3000

# 3. Telegram, local testing only (polling)
cd backend && python -m mamaspace.telegram_bot
```

> The knowledge base already in Neon keeps working, so you don't need to re-ingest. To rebuild it: put PDFs in `backend/data/`, then run `pip install -r requirements-ingest.txt && python ingest.py`.

## ☁️ Deploy (free)

1. **Rotate your Neon password first** (Neon console → Roles → Reset password), because the old one was published in `ingest.py`.
2. **Backend on Render:** New → Blueprint → select this repo. Fill in `DATABASE_URL`, `GROQ_API_KEY`, `TELEGRAM_BOT_TOKEN` and `ALLOWED_ORIGINS` (your Vercel URL). On startup the server **registers the Telegram webhook itself**, using Render's public URL.
3. **Frontend on Vercel:** import the repo, set **Root Directory = `frontend`**, and add `NEXT_PUBLIC_API_URL=https://<your-render-app>.onrender.com` and `NEXT_PUBLIC_TELEGRAM_BOT=<bot username>`.
4. **Optional, to avoid slow first replies:** Render's free tier sleeps after 15 minutes idle. Telegram retries, so no message is lost, but the first reply can take about a minute. A free pinger ([cron-job.org](https://cron-job.org) or UptimeRobot) calling `https://<your-render-app>.onrender.com/health` every 10 minutes keeps it awake.

Check the bot's status at any time: `https://api.telegram.org/bot<TOKEN>/getWebhookInfo`.

## ✅ Before public launch: clinical checklist
- [ ] Native Amharic and French speakers review the crisis phrases and messages (`safety.py`), the bot text (`telegram_bot.py`) and the UI strings (`frontend/lib/i18n.ts`).
- [ ] Replace the **draft Amharic EPDS** in `checkins.py` with the validated Amharic version (Tesfaye et al., 2010), compare the French items against the validated French EPDS (Guedeney & Fermanian, 1998), and confirm cut-off scores with a clinician.
- [ ] Confirm Groq's data-retention terms match the privacy promise shown to mothers.
- [ ] Re-verify the emergency numbers (907, 991) and add any local maternal mental-health lines.
- [ ] Test Amharic voice notes. Whisper's Amharic accuracy is limited, so the transcript is shown to the mother before the reply.

## 📚 Clinical knowledge base
- **NHS (UK):** postnatal depression symptoms and treatments.
- **March of Dimes:** postpartum mental health, PPD, PPA and PTSD guidance.
- **Cleveland Clinic:** PPD causes, risk factors and coping strategies.
- **Hackensack Meridian Health:** supporting a loved one with postpartum anxiety or depression.

EPDS: Cox, J.L., Holden, J.M., & Sagovsky, R. (1987). *Detection of postnatal depression: Development of the 10-item Edinburgh Postnatal Depression Scale.* British Journal of Psychiatry, 150, 782–786.
