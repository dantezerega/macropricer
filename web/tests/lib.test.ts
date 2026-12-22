// Unit tests. All inputs are SYNTHETIC.
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fmtBp, fmtBpAbs, fmtCents, fmtCount, fmtPct, fmtTimeET, fmtDateTimeET, etDateKey } from "@/lib/format";
import { countdown, fmtAge, isStale } from "@/lib/time";
import { segments, niceRange } from "@/lib/series";
import { kalshiReadout, comparisonReadout } from "@/lib/readout";
import { LatestSchema, type HistoryPoint, type Summary } from "@/lib/schema";

const synthetic = JSON.parse(readFileSync(path.join(__dirname, "..", "lib", "synthetic", "site.json"), "utf8")).latest;

describe("format", () => {
  it("signs and units basis points", () => {
    expect(fmtBp(20.9756)).toBe("+21.0 bp");
    expect(fmtBp(-3.25)).toBe("\u22123.3 bp");
    expect(fmtBp(-0.04)).toBe("0.0 bp");
    expect(fmtBp(null)).toBe("n/a");
    expect(fmtBpAbs(-1.63)).toBe("1.6 bp");
  });
  it("formats probabilities, cents and counts", () => {
    expect(fmtPct(0.8234)).toBe("82.3%");
    expect(fmtCents(0.84)).toBe("84\u00a2");
    expect(fmtCents(0.005)).toBe("0.5\u00a2");
    expect(fmtCents(null)).toBe("none");
    expect(fmtCount(1730802.68)).toBe("1.73M");
    expect(fmtCount(43865)).toBe("43.9k");
    expect(fmtCount(950)).toBe("950");
  });
  it("shows New York time across DST", () => {
    expect(fmtTimeET("2027-01-27T19:00:00Z")).toBe("2:00 p.m. ET"); // EST
    expect(fmtTimeET("2027-06-09T18:00:00Z")).toBe("2:00 p.m. ET"); // EDT
    expect(fmtDateTimeET("2026-12-21T23:49:00Z")).toBe("Dec 21, 6:49 p.m. ET");
    expect(etDateKey("2027-01-01T03:00:00Z")).toBe("2026-12-31");
  });
});

describe("countdown", () => {
  it("counts down and reports after the decision", () => {
    const c = countdown("2027-01-27T19:00:00Z", new Date("2027-01-26T17:30:00Z"));
    expect(c).toMatchObject({ passed: false, days: 1, hours: 1, minutes: 30 });
    expect(countdown("2027-01-27T19:00:00Z", new Date("2027-01-27T19:00:00Z")).passed).toBe(true);
    expect(countdown("2027-01-27T19:00:00Z", new Date("2027-01-28T00:00:00Z")).text).toBe("Decision released");
  });
  it("is exact across the spring DST change", () => {
    // Mar 14, 2027 is the DST start; the Mar 17 decision is 18:00Z (2 p.m. EDT).
    const c = countdown("2027-03-17T18:00:00Z", new Date("2027-03-13T19:00:00Z")); // Sat 2 p.m. EST
    expect(c).toMatchObject({ passed: false, days: 3, hours: 23, minutes: 0 });
  });
});

describe("staleness", () => {
  it("judges age at view time", () => {
    const now = new Date("2027-01-04T15:00:00Z");
    expect(isStale("2027-01-04T14:30:00Z", now, 3600)).toBe(false);
    expect(isStale("2027-01-04T13:59:00Z", now, 3600)).toBe(true);
    expect(isStale(null, now, 3600)).toBe(true);
    expect(fmtAge(30)).toBe("under 1 min ago");
    expect(fmtAge(3 * 3600 + 300)).toBe("3 h 5 min ago");
  });
});

describe("series", () => {
  const pt = (t: string, v: number | null): HistoryPoint => ({
    t, kalshi_move_bp: v, futures_move_bp: null, gap_bp: null, band_bp: null, label: null, status: null,
  });
  it("breaks the line at collection gaps and missing values", () => {
    const pts = [
      pt("2027-01-04T14:00:00Z", 10), pt("2027-01-04T15:00:00Z", 11),
      pt("2027-01-04T20:00:00Z", 12), // 5 h gap
      pt("2027-01-04T21:00:00Z", null), pt("2027-01-04T22:00:00Z", 13),
    ];
    const r = segments(pts, "kalshi_move_bp");
    expect(r.gaps).toHaveLength(1);
    expect(r.segments.map((s) => s.map((p) => p.v))).toEqual([[10, 11], [12], [13]]);
  });
  it("rounds axis ranges outward", () => {
    expect(niceRange([11.2, 18.9], 5, 10)).toEqual([10, 20]);
    expect(niceRange([20.9, 21.0], 5, 10)).toEqual([15, 25]);
  });
});

describe("schema and readout", () => {
  it("accepts the synthetic export and the real repo copy", () => {
    expect(LatestSchema.safeParse(synthetic).success).toBe(true);
    const real = JSON.parse(readFileSync(path.join(__dirname, "..", "..", "data", "site", "latest.json"), "utf8"));
    const r = LatestSchema.safeParse(real);
    expect(r.success, r.success ? "" : JSON.stringify(r.error.issues[0])).toBe(true);
  });
  it("rejects a malformed export", () => {
    expect(LatestSchema.safeParse({ ...synthetic, generated_at: "yesterday" }).success).toBe(false);
    expect(LatestSchema.safeParse({ upcoming: [] }).success).toBe(false);
  });
  it("builds readouts from fixed templates", () => {
    const s: Summary = synthetic.upcoming[0].latest;
    const k = kalshiReadout(s, "2027-01-27");
    expect(k).toMatch(/^Kalshi's most likely outcome for Jan 27 is .+, at \d+%; the probability-weighted move is [+\u2212]?\d+\.\d bp\.$/);
    expect(comparisonReadout(s, "2027-01-27")).toMatch(/friction band\.$/);
    const incomplete = { ...s, kalshi: { ...s.kalshi, complete: false, expected_move_bp: null } };
    expect(kalshiReadout(incomplete, "2027-01-27")).toMatch(/incomplete/);
  });
  it("never uses banned conclusion words", () => {
    const s: Summary = synthetic.upcoming[0].latest;
    const text = kalshiReadout(s, "2027-01-27") + comparisonReadout(s, "2027-01-27");
    expect(text).not.toMatch(/arbitrage|\bedge\b|mispric/i);
  });
});
