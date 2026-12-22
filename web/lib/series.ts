// History series helpers. A gap in collection is never bridged by a line.
import type { HistoryPoint } from "./schema";

/** Longest normal spacing between snapshots: hourly runs plus GitHub's
 * scheduling delays. A longer spacing is shown as a gap. */
export const MAX_SPACING_MINUTES = 135;

export type Pt = { t: number; v: number; rebuilt: boolean };
export type Gap = { from: number; to: number };

export function segments(
  points: HistoryPoint[],
  key: "kalshi_move_bp" | "futures_move_bp",
  maxSpacingMin = MAX_SPACING_MINUTES,
): { segments: Pt[][]; gaps: Gap[] } {
  const segs: Pt[][] = [];
  const gaps: Gap[] = [];
  let cur: Pt[] = [];
  let prevT: number | null = null;
  for (const p of points) {
    const t = Date.parse(p.t);
    const v = p[key];
    if (prevT != null && t - prevT > maxSpacingMin * 60_000) {
      gaps.push({ from: prevT, to: t });
      if (cur.length) segs.push(cur);
      cur = [];
    }
    if (v == null) {
      // A snapshot without a value (e.g. incomplete book) also breaks the line.
      if (cur.length) segs.push(cur);
      cur = [];
    } else {
      cur.push({ t, v, rebuilt: Boolean(p.rebuilt) });
    }
    prevT = t;
  }
  if (cur.length) segs.push(cur);
  return { segments: segs, gaps };
}

/** Round axis bounds outward to a step, with a minimum span. */
export function niceRange(values: number[], step: number, minSpan: number): [number, number] {
  if (!values.length) return [0, minSpan];
  let lo = Math.floor(Math.min(...values) / step) * step;
  let hi = Math.ceil(Math.max(...values) / step) * step;
  if (hi - lo < minSpan) {
    const mid = (hi + lo) / 2;
    lo = Math.floor((mid - minSpan / 2) / step) * step;
    hi = lo + Math.ceil(minSpan / step) * step;
  }
  return [lo, hi];
}
