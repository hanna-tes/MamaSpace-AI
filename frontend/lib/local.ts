/**
 * Everything personal is stored ONLY on the mother's own device (localStorage).
 * The MamaSpeace server never saves conversations or check-ins.
 */

export type StoredMessage = {
  role: "user" | "assistant";
  content: string;
  crisis?: boolean;
  sources?: string[];
  error?: boolean;
};

export type Checkin =
  | { kind: "mood"; score: number; note?: string; at: string }
  | { kind: "epds"; score: number; band: string; at: string };

const CHAT_KEY = "mamaspace.chat";
const CHECKINS_KEY = "mamaspace.checkins";

function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function write(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage full or blocked: the app still works, it just won't remember */
  }
}

export const loadChat = () => read<StoredMessage[]>(CHAT_KEY, []);
export function saveChat(messages: StoredMessage[]) {
  if (messages.length === 0) {
    try {
      localStorage.removeItem(CHAT_KEY);
    } catch {
      /* ignore */
    }
    return;
  }
  write(CHAT_KEY, messages.slice(-60));
}

export const loadCheckins = () => read<Checkin[]>(CHECKINS_KEY, []);
export function addCheckin(c: Checkin) {
  write(CHECKINS_KEY, [c, ...loadCheckins()].slice(0, 120));
}

/** Last N mood scores, most recent first. */
export function recentMoods(n = 3): number[] {
  return loadCheckins()
    .filter((c) => c.kind === "mood")
    .slice(0, n)
    .map((c) => c.score);
}

/** "Delete from this phone": removes everything MamaSpeace kept on this device. */
export function deleteEverything() {
  try {
    for (const key of Object.keys(localStorage)) {
      if (key.startsWith("mamaspace.") && key !== "mamaspace.lang") localStorage.removeItem(key);
    }
    sessionStorage.clear();
  } catch {
    /* ignore */
  }
}
