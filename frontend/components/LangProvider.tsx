"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { strings, type Lang, type Strings } from "@/lib/i18n";

type Ctx = { lang: Lang; t: Strings; setLang: (l: Lang) => void };

const LangContext = createContext<Ctx | null>(null);
const KEY = "mamaspace.lang";

function initialLang(): Lang {
  const nav = (typeof navigator !== "undefined" ? navigator.language : "").slice(0, 2);
  return nav === "en" || nav === "fr" ? nav : "am";
}

export function LangProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("am");

  useEffect(() => {
    try {
      const saved = localStorage.getItem(KEY);
      setLangState(saved === "en" || saved === "am" || saved === "fr" ? saved : initialLang());
    } catch {
      setLangState(initialLang());
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  function setLang(l: Lang) {
    setLangState(l);
    try {
      localStorage.setItem(KEY, l);
    } catch {
      /* ignore */
    }
  }

  return <LangContext.Provider value={{ lang, t: strings[lang], setLang }}>{children}</LangContext.Provider>;
}

export function useLang(): Ctx {
  const ctx = useContext(LangContext);
  if (!ctx) throw new Error("useLang must be used inside <LangProvider>");
  return ctx;
}
