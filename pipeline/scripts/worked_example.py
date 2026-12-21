"""Work one real meeting through step by step, for hand-checking.

Usage:
  python scripts/worked_example.py --event KXFEDDECISION-27JAN \
      --futures ../data/futures_manual/<your-file>.json [--at 2027-01-04T21:00:00Z]

Kalshi quotes are rebuilt from 1-minute candlesticks at --at (default: the
timestamp of the futures contract used), so both legs are paired in time.
Output is Markdown on stdout. Write it under local/ if the futures file is
not licensed for publication.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macropricer import config  # noqa: E402
from macropricer.compare import compare  # noqa: E402
from macropricer.futures_math import implied_path, two_outcome_probabilities  # noqa: E402
from macropricer.kalshi_math import implied_distribution  # noqa: E402
from macropricer.sources import fomc_calendar, kalshi, kalshi_history, nyfed  # noqa: E402
from macropricer.sources.futures import ManualFileSource  # noqa: E402
from macropricer.timeutil import et_date, parse_utc, to_iso  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", required=True)
    ap.add_argument("--futures", required=True)
    ap.add_argument("--at", help="ISO UTC time for the Kalshi book (default: futures quote time)")
    a = ap.parse_args()

    p = print
    meetings = fomc_calendar.fetch_meetings()
    live = {e.event_ticker: e for e in kalshi.fetch_decision_events()}
    if a.event not in live:
        sys.exit(f"{a.event} not among open events: {sorted(live)}")
    ev_live = live[a.event]
    fsrc = ManualFileSource(a.futures)
    quotes = fsrc.quotes()
    any_q = next(iter(quotes.values()))

    # Futures leg first (it fixes the pairing time).
    first_guess = parse_utc(a.at) if a.at else max(q.as_of for q in quotes.values())
    as_of_date = et_date(first_guess)
    effr = [o for o in nyfed.fetch_effr(40) if o.date < as_of_date]
    spot = effr[-1]
    realized = {o.date: o.effr for o in effr}
    path = implied_path(meetings, quotes, spot, as_of_date, realized)
    fut = next(r for r in path if r.meeting.decision_date == ev_live.meeting_date)
    at = parse_utc(a.at) if a.at else fut.quote_as_of
    ev = kalshi_history.event_at(ev_live, at)
    k = implied_distribution(ev)
    c = compare(k, ev.as_of, fut)

    p(f"# Worked example: FOMC decision {ev.meeting_date}\n")
    p(f"Futures source: {any_q.source}\n")
    p("## Inputs\n")
    p(f"- Scheduled meetings (federalreserve.gov): "
      + ", ".join(str(m.decision_date) for m in meetings if m.decision_date >= as_of_date))
    p(f"- Latest EFFR before {as_of_date}: **{spot.effr:.2f}%** on {spot.date} "
      f"(target range {spot.target_low:.2f}-{spot.target_high:.2f}%, {spot.source})")
    p("- Futures:")
    for (y, m), q in sorted(quotes.items()):
        p(f"  - {q.contract}: {q.price:.4f} -> implied average {100 - q.price:.4f}% (as of {to_iso(q.as_of)})")

    p("\n## Step 1: futures expected move\n")
    for r in path:
        if r.meeting.decision_date > ev_live.meeting_date:
            break
        p(f"**Meeting {r.meeting.decision_date}** (method: {r.method}, flags: {r.flags or 'none'})\n")
        for s in r.steps:
            p(f"    {s}")
        p("")
    probs = two_outcome_probabilities(fut.move_bp)
    p("Two-outcome split (ASSUMES only the two adjacent 25 bp outcomes): "
      + ", ".join(f"{m:+d} bp: {pr:.1%}" for m, pr in probs.items()) + "\n")

    p(f"## Step 2: Kalshi expected move ({ev.event_ticker}, book as of {to_iso(ev.as_of)})\n")
    for n in ev.notes:
        p(f"- {n}")
    p("\n| Outcome | Size (bp) | Bid | Ask | Mid | Half-spread | Flags | Normalized p |")
    p("|---|---:|---:|---:|---:|---:|---|---:|")
    for o in k.outcomes:
        q = o.quote
        b = f"{q.yes_bid:.2f}" if q.yes_bid is not None else "none"
        s = f"{q.yes_ask:.2f}" if q.yes_ask is not None else "none"
        pr = k.probabilities.get(q.ticker)
        p(f"| {q.label} | {q.move_bp:+d} | {b} | {s} | {o.mid:.4f} | {o.half_spread:.4f} | "
          f"{', '.join(o.flags)} | {pr:.4f} |")
    p(f"\nRaw sum of mids = **{k.raw_sum:.4f}** (normalized to 1).")
    terms = " + ".join(f"({o.quote.move_bp:+d} x {o.mid:.4f})" for o in k.outcomes)
    raw_e = sum(o.quote.move_bp * o.mid for o in k.outcomes)
    p(f"\nE = [{terms}] / {k.raw_sum:.4f} = {raw_e:.4f} / {k.raw_sum:.4f} = **{k.expected_move_bp:+.2f} bp**")
    for s in k.assumptions:
        p(f"\n- Assumption: {s}")

    p("\n## Step 3: friction band\n")
    b = c.band
    p("| Outcome | Sensitivity \\|dE/dm\\| (bp per 1.00) | Half-spread | Fee/contract | Spread bp | Fee bp |")
    p("|---|---:|---:|---:|---:|---:|")
    for r in b.rows:
        p(f"| {r.ticker.rsplit('-', 1)[-1]} | {r.sensitivity_bp:.2f} | {r.half_spread:.4f} | {r.fee:.4f} | "
          f"{r.spread_bp:.3f} | {r.fee_bp:.3f} |")
    p(f"\nSensitivity = |size - E| / raw sum. Fee = {config.KALSHI_TAKER_FEE_COEF} x P x (1-P).")
    p(f"\n- Kalshi spread: {b.kalshi_spread_bp:.3f} bp")
    p(f"- Kalshi fee: {b.kalshi_fee_bp:.3f} bp")
    p(f"- Futures tick: {config.ZQ_TICK} x 100 x amplification {fut.amplification:.2f} = {b.futures_tick_bp:.3f} bp")
    p(f"- **Band = {b.total_bp:.2f} bp**")
    for n in b.notes:
        p(f"- Caveat: {n}")

    p("\n## Step 4: comparison\n")
    p(f"- Kalshi as of {to_iso(c.kalshi_as_of)}, futures ({fut.contract}) as of {to_iso(c.futures_as_of)}: "
      f"{c.seconds_apart / 60:.1f} min apart (limit {config.PAIRING_WINDOW_SECONDS // 60})")
    p(f"- Gap = {k.expected_move_bp:+.2f} - ({fut.move_bp:+.2f}) = **{c.gap_bp:+.2f} bp**")
    p(f"- Status: {c.status}; label: **{c.label}**")
    for r in c.reasons:
        p(f"- {r}")


if __name__ == "__main__":
    main()
