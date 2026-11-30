"use client";

import { CallButtons } from "@/components/CrisisPanel";
import { useLang } from "@/components/LangProvider";

// Static and backend-free on purpose: this page must work even with no AI and bad internet.
export default function HelpPage() {
  const { t } = useLang();
  return (
    <div className="mx-auto max-w-2xl py-8">
      <h1 className="text-4xl text-alarm">{t.helpTitle}</h1>
      <p className="mt-3 text-lg">{t.helpLead}</p>
      <p className="mt-2 text-ink-soft">{t.helpTired}</p>

      <div className="mt-6">
        <CallButtons />
      </div>

      <ol className="mt-8 space-y-4">
        {t.helpSteps.map((s, i) => (
          <li key={s} className="flex gap-4">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-jade-mist font-bold text-jade-deep">
              {i + 1}
            </span>
            <p className="pt-0.5">{s}</p>
          </li>
        ))}
      </ol>

      <section className="mt-10 rounded-[1.5rem] border border-line bg-linen p-6">
        <h2 className="text-xl">{t.helpSignsTitle}</h2>
        <ul className="prose-mama mt-3">
          {t.helpSigns.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
