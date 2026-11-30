"use client";

import { useEffect, useRef, useState } from "react";
import { CallButtons } from "@/components/CrisisPanel";
import { useLang } from "@/components/LangProvider";
import { Markdown } from "@/components/Markdown";
import { AdeyMark } from "@/components/Tibeb";
import { sendChat, transcribe } from "@/lib/api";
import { deleteEverything, loadChat, saveChat, type StoredMessage } from "@/lib/local";

type Msg = StoredMessage;

export default function ChatPage() {
  const { t, lang } = useLang();
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [notice, setNotice] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // The conversation lives ONLY on this phone; the server keeps nothing.
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    setMessages(loadChat());
    setLoaded(true);
  }, []);
  useEffect(() => {
    if (loaded) saveChat(messages);
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy, loaded]);

  async function send(text: string) {
    const msg = text.trim();
    if (!msg || busy) return;
    setInput("");
    setNotice("");
    const previous = messages;
    setMessages((m) => [...m, { role: "user", content: msg }]);
    setBusy(true);
    try {
      const r = await sendChat(msg, previous, lang);
      setMessages((m) => [...m, { role: "assistant", content: r.reply, crisis: r.crisis, sources: r.sources }]);
    } catch {
      setMessages((m) => [...m, { role: "assistant", content: t.errorSend, error: true }]);
      setInput(msg);
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  async function toggleRecording() {
    if (recording) {
      recorder.current?.stop();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunks.current = [];
      rec.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        setRecording(false);
        const blob = new Blob(chunks.current, { type: rec.mimeType || "audio/webm" });
        if (blob.size < 1000) return;
        setTranscribing(true);
        try {
          const text = await transcribe(blob);
          // Put the words in the box so she can check them before sending.
          setInput((cur) => (cur ? cur + " " : "") + text);
          inputRef.current?.focus();
        } catch {
          setNotice(t.errorSend);
        } finally {
          setTranscribing(false);
        }
      };
      recorder.current = rec;
      rec.start();
      setRecording(true);
      // Safety stop after 2 minutes.
      setTimeout(() => rec.state === "recording" && rec.stop(), 120_000);
    } catch {
      setNotice(t.micDenied);
    }
  }

  async function clearAll() {
    if (!confirm(t.clearConfirm)) return;
    deleteEverything();
    setMessages([]);
    setNotice(t.cleared);
  }

  return (
    <div className="mx-auto flex max-w-2xl flex-col pt-6">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h1 className="text-2xl md:text-3xl">{t.chatTitle}</h1>
        {messages.length > 0 && (
          <button onClick={clearAll} className="text-sm text-ink-soft underline underline-offset-4 hover:text-alarm">
            {t.clearChat}
          </button>
        )}
      </div>

      <ol className="flex flex-col gap-4" aria-live="polite">
        <Assistant>
          <p>{t.chatGreeting}</p>
        </Assistant>

        {messages.length === 0 && (
          <li className="flex items-start gap-2 pl-11 text-sm text-ink-soft">
            <svg aria-hidden="true" className="mt-0.5 shrink-0 text-jade" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="5" y="11" width="14" height="10" rx="2" />
              <path d="M8 11V7a4 4 0 0 1 8 0v4" />
            </svg>
            <span>
              {t.privacyShort} {t.sharedPhone}
            </span>
          </li>
        )}

        {messages.length === 0 && (
          <li className="flex flex-wrap gap-2 pl-11">
            {t.starters.map((s) => (
              <button
                key={s}
                onClick={() => send(s)}
                className="rounded-full border border-line bg-linen px-4 py-2 text-left text-[0.95rem] text-ink hover:border-jade hover:bg-jade-mist"
              >
                {s}
              </button>
            ))}
          </li>
        )}

        {messages.map((m, i) =>
          m.role === "user" ? (
            <li key={i} className="ml-auto max-w-[85%] rounded-bubble rounded-br-md bg-berry px-4 py-2.5 whitespace-pre-wrap text-white">
              {m.content}
            </li>
          ) : m.crisis ? (
            <li key={i} className="rounded-[1.5rem] border-2 border-alarm bg-alarm-mist p-5 [&_strong]:text-alarm">
              <div className="mb-4">
                <CallButtons />
              </div>
              <Markdown>{m.content}</Markdown>
            </li>
          ) : (
            <Assistant key={i} error={m.error}>
              <Markdown>{m.content}</Markdown>
              {m.sources && m.sources.length > 0 && (
                <p className="mt-3 border-t border-jade/15 pt-2 text-sm text-ink-soft">
                  {t.sourcesLabel}: {m.sources.join(", ")}
                </p>
              )}
            </Assistant>
          ),
        )}

        {busy && (
          <Assistant>
            <span className="sr-only">{t.thinking}</span>
            <span aria-hidden="true" className="flex gap-1 py-1">
              <span className="dot h-2 w-2 rounded-full bg-jade" />
              <span className="dot h-2 w-2 rounded-full bg-jade" />
              <span className="dot h-2 w-2 rounded-full bg-jade" />
            </span>
          </Assistant>
        )}
      </ol>
      <div ref={endRef} className="h-4" />

      {/* Composer stays above the phone tab bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
        className="sticky bottom-20 mt-4 md:bottom-4"
      >
        {(notice || transcribing) && (
          <p role="status" className="mb-2 rounded-xl bg-adey-mist px-3 py-2 text-sm text-ink">
            {transcribing ? t.transcribing : notice}
          </p>
        )}
        <div className="flex items-end gap-2 rounded-[1.75rem] border border-line bg-linen p-2 shadow-[0_8px_30px_-12px_rgb(43_34_64/0.25)]">
          <button
            type="button"
            onClick={toggleRecording}
            disabled={transcribing}
            aria-label={recording ? t.stopRecording : t.record}
            aria-pressed={recording}
            className={`grid h-12 w-12 shrink-0 place-items-center rounded-full ${
              recording ? "recording bg-berry text-white" : "bg-berry-mist text-berry hover:bg-berry hover:text-white"
            } disabled:opacity-50`}
          >
            {recording ? (
              <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
                <rect x="3" y="3" width="12" height="12" rx="2" fill="currentColor" />
              </svg>
            ) : (
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
                <rect x="9" y="3" width="6" height="11" rx="3" />
                <path d="M5 11a7 7 0 0 0 14 0M12 18v3" strokeLinecap="round" />
              </svg>
            )}
          </button>
          <label htmlFor="msg" className="sr-only">
            {t.chatPlaceholder}
          </label>
          <textarea
            id="msg"
            ref={inputRef}
            rows={1}
            value={input}
            maxLength={2000}
            onChange={(e) => setInput(e.target.value)}
            onInput={(e) => {
              const el = e.currentTarget;
              el.style.height = "auto";
              el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input);
              }
            }}
            placeholder={t.chatPlaceholder}
            className="max-h-40 min-h-12 min-w-0 flex-1 resize-none bg-transparent px-2 py-3 text-ink outline-none placeholder:text-ink-soft/70"
          />
          <button
            type="submit"
            disabled={busy || !input.trim()}
            aria-label={t.send}
            className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-jade font-bold text-white hover:bg-jade-deep disabled:opacity-40 md:w-auto md:px-5"
          >
            <span className="hidden md:inline">{t.send}</span>
            <svg className="md:hidden" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M5 12h13M13 6l6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </div>
      </form>
    </div>
  );
}

function Assistant({ children, error }: { children: React.ReactNode; error?: boolean }) {
  return (
    <li className="flex max-w-[92%] items-start gap-3">
      <AdeyMark size={32} className="mt-1 shrink-0" />
      <div
        className={`rounded-bubble rounded-tl-md px-4 py-3 text-ink ${
          error ? "border border-alarm/40 bg-alarm-mist" : "bg-jade-mist"
        }`}
      >
        {children}
      </div>
    </li>
  );
}
