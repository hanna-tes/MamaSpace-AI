"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { Tibeb } from "@/components/Tibeb";
import { TELEGRAM_BOT } from "@/lib/resources";

const MOOD_EMOJI = ["😞", "😔", "😐", "🙂", "😊"];

type Part = "night" | "morning" | "day" | "evening";
function partOfDay(h: number): Part {
  if (h < 5 || h >= 22) return "night";
  if (h < 11) return "morning";
  if (h < 18) return "day";
  return "evening";
}

export default function Home() {
  const { t } = useLang();
  const [part, setPart] = useState<Part>("day");
  useEffect(() => setPart(partOfDay(new Date().getHours())), []);

  const headline = { night: t.heroNight, morning: t.heroMorning, day: t.heroDay, evening: t.heroEvening }[part];

  return (
    <div className="py-8 md:py-14">
      <section className="grid items-center gap-10 md:grid-cols-[1.15fr_1fr]">
        <div>
          <h1 className="max-w-[16ch] text-[2.6rem] text-ink md:text-6xl">{headline}</h1>
          <p className="mt-5 max-w-[52ch] text-lg text-ink-soft">{t.heroSub}</p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              href="/chat"
              className="rounded-full bg-jade px-7 py-3.5 text-lg font-bold text-white no-underline shadow-[0_6px_0_var(--color-jade-deep)] transition-transform hover:-translate-y-0.5 active:translate-y-0.5 active:shadow-[0_2px_0_var(--color-jade-deep)]"
            >
              {t.startTalking}
            </Link>
            {TELEGRAM_BOT && (
              <a
                href={`https://t.me/${TELEGRAM_BOT}`}
                className="rounded-full px-4 py-3 text-ink-soft underline decoration-adey decoration-2 underline-offset-4 hover:text-ink"
              >
                {t.homeTelegram}
              </a>
            )}
          </div>
        </div>

        {/* A glimpse of a real exchange: shows what talking here feels like. */}
        <figure aria-hidden="true" className="relative hidden md:block">
          <div className="overflow-hidden rounded-[1.75rem] border border-line bg-linen">
            <Tibeb height={12} />
            <div className="space-y-3 p-6 text-[0.98rem]">
              <p className="ml-auto max-w-[80%] rounded-bubble rounded-br-md bg-berry-mist px-4 py-2.5 text-ink">
                በጣም ደክሞኛል፤ ብቸኝነትም ይሰማኛል።
              </p>
              <div className="max-w-[88%] rounded-bubble rounded-bl-md bg-jade-mist px-4 py-3 text-ink">
                <p>አይዞሽ እናቴ። ይህ ድካም ብዙ እናቶች ያጋጥማቸዋል፤ ያንቺ ጥፋት አይደለም።</p>
                <p className="mt-2 text-ink-soft">ሕፃኑ ሲተኛ አብረሽ ጋደም ለማለት ሞክሪ…</p>
              </div>
              <p className="ml-auto max-w-[80%] rounded-bubble rounded-br-md bg-berry-mist px-4 py-2.5 text-ink">
                I feel like a bad mother.
              </p>
            </div>
          </div>
        </figure>
      </section>

      <section className="mt-14 grid grid-cols-[minmax(0,1fr)] gap-4 md:grid-cols-2">
        <div className="min-w-0 rounded-[1.5rem] border border-line bg-linen p-5 sm:p-6">
          <h2 className="text-2xl">{t.homeCheckinTitle}</h2>
          <p className="mt-1 text-ink-soft">{t.homeCheckinBody}</p>
          <div className="mt-5 flex justify-between gap-1" role="group" aria-label={t.homeCheckinTitle}>
            {MOOD_EMOJI.map((e, i) => (
              <Link
                key={e}
                href={`/check-in?mood=${i + 1}`}
                aria-label={t.moods[i]}
                className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-netela text-2xl no-underline transition-transform hover:scale-110 hover:bg-adey-mist sm:h-14 sm:w-14 sm:text-3xl"
              >
                {e}
              </Link>
            ))}
          </div>
        </div>

        <Link
          href="/check-in?epds=1"
          className="group flex min-w-0 flex-col justify-between rounded-[1.5rem] bg-ink p-5 text-white no-underline sm:p-6"
        >
          <div>
            <h2 className="text-2xl text-white">{t.homeEpdsTitle}</h2>
            <p className="mt-1 text-white/75">{t.homeEpdsBody}</p>
          </div>
          <div className="mt-6 flex items-center gap-1.5" aria-hidden="true">
            {Array.from({ length: 10 }, (_, i) => (
              <span
                key={i}
                className="h-2 flex-1 rounded-full bg-white/20 transition-colors group-hover:bg-adey"
                style={{ transitionDelay: `${i * 30}ms` }}
              />
            ))}
          </div>
        </Link>
      </section>

      <section className="mt-12 grid gap-6 border-t border-line pt-8 md:grid-cols-[auto_1fr]">
        <h2 className="flex items-center gap-2 self-start text-xl">
          <svg aria-hidden="true" className="text-jade" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <rect x="5" y="11" width="14" height="10" rx="2" />
            <path d="M8 11V7a4 4 0 0 1 8 0v4" />
          </svg>
          {t.privacyTitle}
        </h2>
        <ul className="prose-mama max-w-[64ch] text-ink-soft">
          {t.privacyPoints.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      </section>

      <p className="mt-8 max-w-[70ch] text-sm text-ink-soft">{t.notDoctor}</p>
    </div>
  );
}
