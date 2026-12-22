// Number and time formatting. Every displayed number carries its unit; times are
// New York time. Rounding matches the exported JSON (round half away from zero).
const MINUS = "\u2212";
const ET_ZONE = "America/New_York";

function roundTo(x: number, digits: number): number {
  const f = 10 ** digits;
  return (Math.sign(x) * Math.round(Math.abs(x) * f)) / f;
}

/** "+21.0 bp", "−3.2 bp", "0.0 bp" */
export function fmtBp(x: number | null | undefined, digits = 1): string {
  if (x == null) return "n/a";
  const r = roundTo(x, digits);
  const s = Math.abs(r).toFixed(digits);
  if (r > 0) return `+${s} bp`;
  if (r < 0) return `${MINUS}${s} bp`;
  return `${s} bp`;
}

/** Unsigned bp, for magnitudes such as a friction band: "1.6 bp" */
export function fmtBpAbs(x: number | null | undefined, digits = 1): string {
  if (x == null) return "n/a";
  return `${Math.abs(roundTo(x, digits)).toFixed(digits)} bp`;
}

/** Probability 0..1 as "82.4%" */
export function fmtPct(p: number | null | undefined, digits = 1): string {
  if (p == null) return "n/a";
  return `${roundTo(p * 100, digits).toFixed(digits)}%`;
}

/** Kalshi price in dollars as cents: 0.84 -> "84¢", 0.005 -> "0.5¢" */
export function fmtCents(x: number | null | undefined): string {
  if (x == null) return "none";
  const c = roundTo(x * 100, 1);
  return `${Number.isInteger(c) ? c.toFixed(0) : c.toFixed(1)}\u00a2`;
}

/** Percent rate: 4.14 -> "4.14%" */
export function fmtRate(x: number | null | undefined): string {
  return x == null ? "n/a" : `${x.toFixed(2)}%`;
}

/** Contract counts: 1730802.68 -> "1.73M", 43865 -> "43.9k" */
export function fmtCount(x: number): string {
  if (x >= 1e6) return `${(x / 1e6).toFixed(2)}M`;
  if (x >= 1e4) return `${(x / 1e3).toFixed(1)}k`;
  return Math.round(x).toLocaleString("en-US");
}

function etParts(d: Date): Record<string, string> {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: ET_ZONE,
    weekday: "short",
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).formatToParts(d);
  return Object.fromEntries(parts.map((p) => [p.type, p.value]));
}

function ampm(p: Record<string, string>): string {
  return p.dayPeriod?.toUpperCase() === "PM" ? "p.m." : "a.m.";
}

/** "6:49 p.m. ET" */
export function fmtTimeET(iso: string): string {
  const p = etParts(new Date(iso));
  return `${p.hour}:${p.minute} ${ampm(p)} ET`;
}

/** "Dec 21, 6:49 p.m. ET" */
export function fmtDateTimeET(iso: string): string {
  const p = etParts(new Date(iso));
  return `${p.month} ${p.day}, ${p.hour}:${p.minute} ${ampm(p)} ET`;
}

/** "Wed, Jan 27, 2027" for a calendar date (YYYY-MM-DD, no time zone shift) */
export function fmtDecisionDate(ymd: string): string {
  const [y, m, d] = ymd.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d, 12));
  return new Intl.DateTimeFormat("en-US", {
    timeZone: "UTC", weekday: "short", month: "short", day: "numeric", year: "numeric",
  }).format(dt);
}

/** "Jan 27" */
export function fmtShortDate(ymd: string): string {
  const [y, m, d] = ymd.split("-").map(Number);
  return new Intl.DateTimeFormat("en-US", { timeZone: "UTC", month: "short", day: "numeric" }).format(
    new Date(Date.UTC(y, m - 1, d, 12)),
  );
}

/** Calendar date in New York for an instant: "2026-12-21" */
export function etDateKey(iso: string): string {
  const p = new Intl.DateTimeFormat("en-CA", {
    timeZone: ET_ZONE, year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date(iso));
  const get = (t: string) => p.find((x) => x.type === t)?.value;
  return `${get("year")}-${get("month")}-${get("day")}`;
}
