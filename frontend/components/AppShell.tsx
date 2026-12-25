"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LANGS, type Lang } from "@/lib/i18n";
import { useLang } from "./LangProvider";
import { AdeyMark, Tibeb } from "./Tibeb";

function IconTalk() {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M4 5h16v11H9l-5 4z" strokeLinejoin="round" />
    </svg>
  );
}
function IconHome() {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M4 11l8-6 8 6v9h-5v-6H9v6H4z" strokeLinejoin="round" />
    </svg>
  );
}
function IconSun() {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2" strokeLinecap="round" />
    </svg>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { t, lang, setLang } = useLang();
  const path = usePathname();

  const nav = [
    { href: "/", label: t.navHome, icon: <IconHome /> },
    { href: "/chat", label: t.navTalk, icon: <IconTalk /> },
    { href: "/check-in", label: t.navCheckin, icon: <IconSun /> },
  ];

  return (
    <div className="flex min-h-dvh flex-col">
      <Tibeb height={10} />
      <header className="sticky top-0 z-20 border-b border-line bg-netela/90 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center gap-2 px-3 py-3 sm:gap-3 sm:px-4">
          <Link href="/" className="flex items-center gap-2 text-ink no-underline">
            <AdeyMark size={26} className="shrink-0" />
            <span className="flex flex-col leading-tight">
              <span className="font-display text-lg sm:text-xl">{t.brand}</span>
              <span className="text-xs whitespace-nowrap text-ink-soft">
                <span className="sm:hidden">{t.brandSubShort}</span>
                <span className="hidden sm:inline">{t.brandSub}</span>
              </span>
            </span>
          </Link>

          <nav className="ml-6 hidden gap-1 md:flex" aria-label="Main">
            {nav.map((n) => (
              <Link
                key={n.href}
                href={n.href}
                aria-current={path === n.href ? "page" : undefined}
                className={`rounded-full px-4 py-1.5 text-[0.95rem] ${
                  path === n.href ? "bg-jade-mist text-jade-deep" : "text-ink-soft hover:text-ink"
                }`}
              >
                {n.label}
              </Link>
            ))}
          </nav>

          <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
            <label className="relative flex items-center rounded-full border border-line bg-linen text-sm text-ink-soft focus-within:border-jade hover:text-ink">
              <span className="sr-only">{t.language} / Language / ቋንቋ / Langue</span>
              <svg aria-hidden="true" className="pointer-events-none absolute left-2.5" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                <circle cx="12" cy="12" r="9" />
                <path d="M3 12h18M12 3c2.5 2.7 2.5 15.3 0 18M12 3c-2.5 2.7-2.5 15.3 0 18" />
              </svg>
              <select
                value={lang}
                onChange={(e) => setLang(e.target.value as Lang)}
                className="cursor-pointer appearance-none bg-transparent py-1.5 pr-2.5 pl-7 outline-none sm:pr-3"
              >
                {LANGS.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.name}
                  </option>
                ))}
              </select>
            </label>
            <Link
              href="/help"
              className="rounded-full bg-alarm px-3 py-1.5 text-sm font-bold whitespace-nowrap text-white hover:bg-[#931f18] sm:px-3.5"
            >
              {t.navHelp}
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 pb-28 md:pb-12">{children}</main>

      {/* Bottom tab bar on phones: thumbs reach it while holding a baby. */}
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-linen/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden"
      >
        <ul className="mx-auto grid max-w-md grid-cols-3">
          {nav.map((n) => {
            const active = path === n.href;
            return (
              <li key={n.href}>
                <Link
                  href={n.href}
                  aria-current={active ? "page" : undefined}
                  className={`flex flex-col items-center gap-0.5 py-2.5 text-xs ${active ? "text-jade-deep" : "text-ink-soft"}`}
                >
                  {n.icon}
                  <span className={active ? "font-bold" : ""}>{n.label}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </div>
  );
}
