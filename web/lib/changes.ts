// "What's changed": the Kalshi expected move for each upcoming meeting, now
// against an earlier captured snapshot. Only captured values are compared; a
// meeting without a value at either end is reported as such, never filled in.
import { fmtBpAbs, fmtDateTimeET, fmtShortDate } from "./format.ts";
import type { HistoryPoint, Upcoming } from "./schema.ts";

export const LOOKBACK_HOURS = 24;
/** Changes smaller than this are reported as unchanged (display rounds to 0.1 bp). */
export const UNCHANGED_BP = 0.05;

export type MoveChange = { label: string; change: string; direction?: "up" | "down" };
export type ChangeSet = { since: string | null; sinceLabel: string; fullLookback: boolean; changes: MoveChange[] };

function latestPoint(h: HistoryPoint[]): HistoryPoint | undefined {
  return h.length ? h[h.length - 1] : undefined;
}

/** The reference time: the last snapshot at least LOOKBACK_HOURS before the
 * newest one, or the first snapshot if collection is younger than that. */
export function referenceTime(upcoming: Upcoming[]): { t: string | null; full: boolean } {
  const all = upcoming.flatMap((u) => u.history.map((p) => p.t)).sort();
  if (all.length < 2) return { t: null, full: false };
  const newest = Date.parse(all[all.length - 1]);
  const cutoff = newest - LOOKBACK_HOURS * 3600_000;
  const before = all.filter((t) => Date.parse(t) <= cutoff);
  if (before.length) return { t: before[before.length - 1], full: true };
  return { t: all[0], full: false };
}

export function moveChanges(upcoming: Upcoming[]): ChangeSet {
  const ref = referenceTime(upcoming);
  if (!ref.t) return { since: null, sinceLabel: "", fullLookback: false, changes: [] };
  const sinceLabel = `Since ${fmtDateTimeET(ref.t)}`;
  const changes = upcoming.map((u): MoveChange => {
    const label = `${fmtShortDate(u.decision_date)} decision`;
    const now = latestPoint(u.history);
    const then = u.history.find((p) => p.t === ref.t);
    if (!now || now.t === ref.t) return { label, change: "No later snapshot yet" };
    if (now.kalshi_move_bp == null) return { label, change: "No current value: order book incomplete" };
    if (!then || then.kalshi_move_bp == null) return { label, change: "No value captured at the earlier time" };
    const d = now.kalshi_move_bp - then.kalshi_move_bp;
    if (Math.abs(d) < UNCHANGED_BP) return { label, change: "Unchanged (less than 0.05 bp)" };
    return d > 0
      ? { label, change: `Up ${fmtBpAbs(d)}`, direction: "up" }
      : { label, change: `Down ${fmtBpAbs(d)}`, direction: "down" };
  });
  return { since: ref.t, sinceLabel, fullLookback: ref.full, changes };
}
