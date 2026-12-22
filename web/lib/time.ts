// View-time calculations: countdown and staleness are computed from the data's
// own timestamps and the viewer's clock, never from the build time.

export type Countdown =
  | { passed: false; days: number; hours: number; minutes: number; text: string }
  | { passed: true; text: string };

export function countdown(decisionIso: string, now: Date): Countdown {
  const ms = Date.parse(decisionIso) - now.getTime();
  if (ms <= 0) return { passed: true, text: "Decision released" };
  const totalMin = Math.floor(ms / 60000);
  const days = Math.floor(totalMin / 1440);
  const hours = Math.floor((totalMin % 1440) / 60);
  const minutes = totalMin % 60;
  const text = days > 0 ? `${days} d ${hours} h ${minutes} min` : hours > 0 ? `${hours} h ${minutes} min` : `${minutes} min`;
  return { passed: false, days, hours, minutes, text };
}

export function ageSeconds(asOfIso: string, now: Date): number {
  return (now.getTime() - Date.parse(asOfIso)) / 1000;
}

export function isStale(asOfIso: string | null, now: Date, maxAgeSeconds: number): boolean {
  if (!asOfIso) return true;
  return ageSeconds(asOfIso, now) > maxAgeSeconds;
}

/** "12 min ago", "3 h 5 min ago", "2 d ago" */
export function fmtAge(seconds: number): string {
  if (seconds < 60) return "under 1 min ago";
  const m = Math.floor(seconds / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.floor(m / 60);
  if (h < 48) return `${h} h ${m % 60} min ago`;
  return `${Math.floor(h / 24)} d ago`;
}
