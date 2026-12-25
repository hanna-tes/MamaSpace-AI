import type { Lang } from "./i18n";
import type { StoredMessage } from "./local";

const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

const SESSION_KEY = "mamaspace.session";

/**
 * A random, anonymous id kept in this browser. The server uses it ONLY to stop
 * message flooding; it is never stored. No name, phone or email is collected.
 */
function getSessionId(): string {
  try {
    let id = localStorage.getItem(SESSION_KEY);
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem(SESSION_KEY, id);
    }
    return id;
  } catch {
    return "anon-" + Math.random().toString(36).slice(2, 14);
  }
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, init);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json() as Promise<T>;
}

const post = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export type ChatReply = { reply: string; crisis: boolean; sources: string[] };

/** Sends the new message plus the last few turns from this phone, so the AI can follow along. */
export function sendChat(message: string, previous: StoredMessage[], lang: Lang): Promise<ChatReply> {
  const history = previous
    .filter((m) => !m.error)
    .slice(-6)
    .map((m) => ({ role: m.role, content: m.content.slice(0, 4000) }));
  return json("/api/chat", post({ session_id: getSessionId(), message, history, lang }));
}

export async function transcribe(blob: Blob): Promise<string> {
  const form = new FormData();
  const ext = blob.type.includes("ogg") ? "ogg" : blob.type.includes("mp4") ? "mp4" : "webm";
  form.append("audio", blob, `voice.${ext}`);
  const data = await json<{ text: string }>("/api/transcribe", { method: "POST", body: form });
  return data.text;
}

export type EpdsQuestion = { number: number; text: string; options: { label: string; score: number }[] };

export function getEpds(lang: Lang): Promise<{ intro: string; questions: EpdsQuestion[] }> {
  return json(`/api/epds?lang=${lang}`);
}

export type EpdsResult = { total: number; band: "low" | "possible" | "high"; self_harm: boolean; message: string };

/** The server scores the answers and forgets them. */
export function submitEpds(answers: number[], lang: Lang): Promise<EpdsResult> {
  return json("/api/epds", post({ answers, lang }));
}

/** `recent` = her previous moods from this phone, most recent first. */
export function moodReply(mood: number, recent: number[], lang: Lang): Promise<{ message: string }> {
  return json("/api/mood", post({ mood, recent, lang }));
}
