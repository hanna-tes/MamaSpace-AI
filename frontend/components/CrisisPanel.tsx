"use client";

import { EMERGENCY } from "@/lib/resources";
import { useLang } from "./LangProvider";

/** Big tap-to-call buttons. Shown in chat whenever a crisis reply comes back, and on /help. */
export function CallButtons() {
  const { t } = useLang();
  return (
    <div className="grid gap-2 sm:grid-cols-2">
      <a
        href={`tel:${EMERGENCY.ambulance}`}
        className="flex items-center justify-between rounded-2xl bg-alarm px-5 py-4 text-white no-underline hover:bg-[#931f18]"
      >
        <span className="font-bold">{t.callAmbulance}</span>
        <span className="font-display text-3xl tracking-wide">{EMERGENCY.ambulance}</span>
      </a>
      <a
        href={`tel:${EMERGENCY.police}`}
        className="flex items-center justify-between rounded-2xl border-2 border-alarm bg-linen px-5 py-4 text-alarm no-underline hover:bg-alarm-mist"
      >
        <span className="font-bold">{t.callPolice}</span>
        <span className="font-display text-3xl tracking-wide">{EMERGENCY.police}</span>
      </a>
    </div>
  );
}
