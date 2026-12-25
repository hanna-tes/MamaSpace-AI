// Static on purpose: the Help page must work even if the backend is asleep or offline.
// Keep in sync with backend/mamaspace/safety.py (EMERGENCY_NUMBERS).
// Checked Nov 2026: 907 = ambulance (Ethiopian Red Cross), 991 = police. Re-verify before launch.
export const EMERGENCY = {
  ambulance: "907",
  police: "991",
} as const;

export const TELEGRAM_BOT = process.env.NEXT_PUBLIC_TELEGRAM_BOT || "";
