// "What's changed" logic. SYNTHETIC inputs.
import { describe, expect, it } from "vitest";
import { moveChanges, referenceTime } from "@/lib/changes";
import type { HistoryPoint, Upcoming } from "@/lib/schema";

const pt = (t: string, v: number | null): HistoryPoint => ({
  t, kalshi_move_bp: v, futures_move_bp: null, gap_bp: null, band_bp: null, label: null, status: null,
});
const mtg = (date: string, history: HistoryPoint[]) => ({ decision_date: date, history }) as unknown as Upcoming;

describe("move changes", () => {
  it("uses the first snapshot while collection is under 24 h old", () => {
    const u = [mtg("2027-01-27", [pt("2027-01-04T15:00:00Z", 20.0), pt("2027-01-04T20:00:00Z", 20.46)])];
    expect(referenceTime(u)).toEqual({ t: "2027-01-04T15:00:00Z", full: false });
    const s = moveChanges(u);
    expect(s.sinceLabel).toBe("Since Jan 4, 10:00 a.m. ET");
    expect(s.changes[0]).toMatchObject({ label: "Jan 27 decision", change: "Up 0.5 bp", direction: "up" });
  });
  it("uses the last snapshot at least 24 h before the newest", () => {
    const h = [pt("2027-01-03T10:00:00Z", 25), pt("2027-01-03T14:00:00Z", 22), pt("2027-01-03T18:00:00Z", 30), pt("2027-01-04T15:00:00Z", 21)];
    const s = moveChanges([mtg("2027-01-27", h)]);
    expect(s.since).toBe("2027-01-03T14:00:00Z");
    expect(s.fullLookback).toBe(true);
    expect(s.changes[0].change).toBe("Down 1.0 bp");
  });
  it("reports missing values instead of filling them", () => {
    const s = moveChanges([
      mtg("2027-01-27", [pt("2027-01-04T15:00:00Z", 20), pt("2027-01-04T16:00:00Z", null)]),
      mtg("2027-03-17", [pt("2027-01-04T15:00:00Z", null), pt("2027-01-04T16:00:00Z", 5)]),
      mtg("2027-04-28", [pt("2027-01-04T15:00:00Z", 3), pt("2027-01-04T16:00:00Z", 3.04)]),
    ]);
    expect(s.changes.map((c) => c.change)).toEqual([
      "No current value: order book incomplete",
      "No value captured at the earlier time",
      "Unchanged (less than 0.05 bp)",
    ]);
  });
  it("shows nothing with fewer than two snapshots", () => {
    expect(moveChanges([mtg("2027-01-27", [pt("2027-01-04T15:00:00Z", 20)])]).since).toBeNull();
  });
});
