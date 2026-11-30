"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { CallButtons } from "@/components/CrisisPanel";
import { useLang } from "@/components/LangProvider";
import { Markdown } from "@/components/Markdown";
import { getEpds, moodReply, submitEpds, type EpdsQuestion, type EpdsResult } from "@/lib/api";
import { addCheckin, deleteEverything, loadCheckins, recentMoods, type Checkin } from "@/lib/local";

const MOOD_EMOJI = ["😞", "😔", "😐", "🙂", "😊"];
// Low moods in berry, okay in gold, good in jade: the same threads as the tibeb.
const MOOD_COLOR = ["var(--color-berry)", "#c97a98", "var(--color-adey)", "#5fa392", "var(--color-jade)"];

export default function CheckInPage() {
  return (
    <Suspense>
      <CheckIn />
    </Suspense>
  );
}

function CheckIn() {
  const { t, lang } = useLang();
  const params = useSearchParams();
  const epdsRef = useRef<HTMLElement>(null);

  const [mood, setMood] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [moodReply, setMoodReply] = useState("");
  const [history, setHistory] = useState<Checkin[]>([]);
  const [error, setError] = useState("");

  // Check-ins live only on this phone.
  const refresh = useCallback(() => setHistory(loadCheckins()), []);

  useEffect(() => {
    const m = Number(params.get("mood"));
    if (m >= 1 && m <= 5) setMood(m);
    if (params.get("epds")) epdsRef.current?.scrollIntoView({ behavior: "smooth" });
    refresh();
  }, [params, refresh]);

  async function save() {
    if (!mood) return;
    setSaving(true);
    setError("");
    const previous = recentMoods(2);
    addCheckin({ kind: "mood", score: mood, note: note.trim() || undefined, at: new Date().toISOString() });
    setNote("");
    refresh();
    try {
      const r = await moodReply(mood, previous, lang);
      setMoodReply(r.message);
    } catch {
      setError(t.errorSend);
    } finally {
      setSaving(false);
    }
  }

  const moods = history.filter((c) => c.kind === "mood").slice(0, 14).reverse();
  const lastEpds = history.find((c) => c.kind === "epds");

  return (
    <div className="mx-auto max-w-2xl py-8">
      <h1 className="text-4xl">{t.checkinTitle}</h1>

      {/* Mood */}
      <section className="mt-6 rounded-[1.5rem] border border-line bg-linen p-6">
        <h2 className="text-2xl">{t.checkinQuestion}</h2>
        <div className="mt-5 grid grid-cols-5 gap-2" role="radiogroup" aria-label={t.checkinQuestion}>
          {MOOD_EMOJI.map((e, i) => {
            const v = i + 1;
            const on = mood === v;
            return (
              <button
                key={v}
                role="radio"
                aria-checked={on}
                onClick={() => {
                  setMood(v);
                  setMoodReply("");
                }}
                className={`flex flex-col items-center gap-1 rounded-2xl border-2 py-3 transition-colors ${
                  on ? "border-jade bg-jade-mist" : "border-transparent bg-netela hover:bg-adey-mist"
                }`}
              >
                <span className="text-4xl leading-none">{e}</span>
                <span className="text-center text-xs leading-tight text-ink-soft">{t.moods[i]}</span>
              </button>
            );
          })}
        </div>
        <label htmlFor="note" className="sr-only">
          {t.notePlaceholder}
        </label>
        <textarea
          id="note"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          maxLength={500}
          rows={3}
          placeholder={t.notePlaceholder}
          className="mt-4 w-full resize-none rounded-2xl border border-line bg-netela px-4 py-3 outline-none focus:border-jade"
        />
        <button
          onClick={save}
          disabled={!mood || saving}
          className="mt-3 rounded-full bg-jade px-6 py-3 font-bold text-white hover:bg-jade-deep disabled:opacity-40"
        >
          {t.saveCheckin}
        </button>
        {error && <p className="mt-3 text-sm text-alarm">{error}</p>}
        {moodReply && (
          <div role="status" className="mt-4 rounded-2xl bg-jade-mist px-4 py-3">
            <Markdown>{moodReply}</Markdown>
          </div>
        )}
      </section>

      {/* History */}
      <section className="mt-6 rounded-[1.5rem] border border-line bg-linen p-6">
        <h2 className="text-xl">{t.historyTitle}</h2>
        {moods.length === 0 ? (
          <p className="mt-2 text-ink-soft">{t.historyEmpty}</p>
        ) : (
          <div className="mt-5 flex h-32 items-end gap-1.5" role="img" aria-label={t.historyTitle}>
            {moods.map((c) => {
              const d = new Date(c.at);
              return (
                <div key={c.at} className="flex h-full flex-1 flex-col items-center gap-1">
                  <div className="flex w-full flex-1 items-end justify-center">
                    <div
                      title={`${d.toLocaleDateString()} · ${t.moods[c.score - 1]}`}
                      className="w-full max-w-7 rounded-t-lg"
                      style={{ height: `${c.score * 20}%`, background: MOOD_COLOR[c.score - 1] }}
                    />
                  </div>
                  <span className="text-[0.65rem] text-ink-soft">{d.getDate()}</span>
                </div>
              );
            })}
          </div>
        )}
        {lastEpds && (
          <p className="mt-4 text-sm text-ink-soft">
            {t.epdsLast}: <strong className="text-ink">{lastEpds.score}/30</strong> ·{" "}
            {new Date(lastEpds.at).toLocaleDateString()}
          </p>
        )}
      </section>

      <section ref={epdsRef} className="mt-6 scroll-mt-24">
        <Epds onDone={refresh} />
      </section>

      {history.length > 0 && (
        <p className="mt-6 text-sm text-ink-soft">
          {t.privacyShort}{" "}
          <button
            onClick={() => {
              if (confirm(t.clearConfirm)) {
                deleteEverything();
                refresh();
              }
            }}
            className="underline underline-offset-4 hover:text-alarm"
          >
            {t.clearChat}
          </button>
        </p>
      )}
    </div>
  );
}

function Epds({ onDone }: { onDone: () => void }) {
  const { t, lang } = useLang();
  const [questions, setQuestions] = useState<EpdsQuestion[] | null>(null);
  const [intro, setIntro] = useState("");
  const [answers, setAnswers] = useState<number[]>([]);
  const [started, setStarted] = useState(false);
  const [result, setResult] = useState<EpdsResult | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getEpds(lang)
      .then((d) => {
        setQuestions(d.questions);
        setIntro(d.intro);
      })
      .catch(() => setError(t.errorSend));
  }, [lang, t.errorSend]);

  async function choose(score: number) {
    const next = [...answers, score];
    setAnswers(next);
    if (next.length === 10) {
      try {
        const r = await submitEpds(next, lang);
        // Keep only the score and band, on this phone, so she can track it over time.
        addCheckin({ kind: "epds", score: r.total, band: r.band, at: new Date().toISOString() });
        setResult(r);
        onDone();
      } catch {
        setError(t.errorSend);
        setAnswers(next.slice(0, 9));
      }
    }
  }

  function restart() {
    setAnswers([]);
    setResult(null);
    setStarted(true);
  }

  if (result) {
    const tone = result.band === "high" || result.self_harm ? "border-alarm bg-alarm-mist" : result.band === "possible" ? "border-adey bg-adey-mist" : "border-jade bg-jade-mist";
    return (
      <div className={`rounded-[1.5rem] border-2 p-6 ${tone}`}>
        <p className="text-ink-soft">{t.epdsScore}</p>
        <p className="font-display text-6xl">
          {result.total}
          <span className="text-2xl text-ink-soft">/30</span>
        </p>
        {result.self_harm && (
          <div className="mt-4">
            <CallButtons />
          </div>
        )}
        <div className="mt-4">
          <Markdown>{result.message}</Markdown>
        </div>
        <p className="mt-3 text-sm font-bold">{t.epdsShow}</p>
        <button onClick={restart} className="mt-5 rounded-full border border-ink/20 bg-linen px-5 py-2.5 hover:border-jade">
          {t.epdsRetake}
        </button>
      </div>
    );
  }

  if (!started || !questions) {
    return (
      <div className="rounded-[1.5rem] bg-ink p-6 text-white">
        <h2 className="text-2xl text-white">{t.epdsTitle}</h2>
        <p className="mt-2 max-w-[60ch] text-white/80">{t.epdsIntroBody}</p>
        {error && <p className="mt-3 text-sm text-adey">{error}</p>}
        <button
          onClick={() => setStarted(true)}
          disabled={!questions}
          className="mt-5 rounded-full bg-adey px-6 py-3 font-bold text-ink hover:bg-[#ecbb58] disabled:opacity-50"
        >
          {t.epdsStart}
        </button>
      </div>
    );
  }

  const n = answers.length;
  const q = questions[Math.min(n, 9)];
  return (
    <div className="rounded-[1.5rem] border border-line bg-linen p-6">
      <div className="flex gap-1.5" aria-hidden="true">
        {questions.map((_, i) => (
          <span key={i} className={`h-2 flex-1 rounded-full ${i < n ? "bg-adey" : i === n ? "bg-jade" : "bg-line"}`} />
        ))}
      </div>
      <p className="mt-4 text-sm text-ink-soft">
        {t.epdsQuestion} {n + 1} {t.epdsOf} 10 · {intro}
      </p>
      <h2 className="mt-2 text-2xl" aria-live="polite">
        {q.text}
      </h2>
      <div className="mt-5 grid gap-2">
        {q.options.map((o) => (
          <button
            key={o.label}
            onClick={() => choose(o.score)}
            disabled={n >= 10}
            className="rounded-2xl border border-line bg-netela px-5 py-3.5 text-left hover:border-jade hover:bg-jade-mist"
          >
            {o.label}
          </button>
        ))}
      </div>
      {n > 0 && (
        <button onClick={() => setAnswers(answers.slice(0, -1))} className="mt-4 text-sm text-ink-soft underline underline-offset-4">
          {t.epdsBack}
        </button>
      )}
      {error && <p className="mt-3 text-sm text-alarm">{error}</p>}
    </div>
  );
}
