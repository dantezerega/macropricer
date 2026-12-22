// The one-sentence readout. Built from fixed templates and the data only.
import { fmtBp, fmtBpAbs, fmtPct, fmtShortDate } from "./format";
import type { Summary } from "./schema";

function outcomePhrase(label: string, move: number): string {
  if (move === 0) return "no change";
  const dir = move > 0 ? "hike" : "cut";
  if (label.includes(">")) return `a ${dir} of more than 25 bp`;
  return `a ${Math.abs(move)} bp ${dir}`;
}

export function kalshiReadout(s: Summary, decisionDate: string): string {
  const k = s.kalshi;
  const day = fmtShortDate(decisionDate);
  if (!k.complete || k.expected_move_bp == null) {
    return `Kalshi's order book for the ${day} decision is incomplete, so no expected move is shown.`;
  }
  const top = [...k.outcomes]
    .filter((o) => o.probability != null)
    .sort((a, b) => (b.probability ?? 0) - (a.probability ?? 0))[0];
  return (
    `Kalshi's most likely outcome for ${day} is ${outcomePhrase(top.label, top.move_bp)}, at ` +
    `${fmtPct(top.probability, 0)}; the probability-weighted move is ${fmtBp(k.expected_move_bp)}.`
  );
}

export function comparisonReadout(s: Summary, decisionDate: string): string {
  const base = kalshiReadout(s, decisionDate);
  const f = s.futures;
  const c = s.comparison;
  if (!f || f.move_bp == null || !c) return `${base} The futures leg could not be computed.`;
  const fut = ` Futures imply ${fmtBp(f.move_bp)}.`;
  if (c.status === "not_comparable") {
    const min = c.seconds_apart != null ? Math.round(c.seconds_apart / 60) : null;
    return `${base}${fut} The two quotes were captured ${min ?? "too many"} min apart, too far apart to compare.`;
  }
  if (c.status !== "ok" || c.gap_bp == null || !c.band) return `${base}${fut}`;
  const within = c.label === "within frictions";
  return (
    `${base}${fut} The ${fmtBpAbs(c.gap_bp)} gap is ${within ? "within" : "larger than"} ` +
    `the ${fmtBpAbs(c.band.total_bp)} friction band.`
  );
}
