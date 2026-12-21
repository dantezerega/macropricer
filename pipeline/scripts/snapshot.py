"""Scheduled job: capture a snapshot, record any new FOMC outcomes.

  python pipeline/scripts/snapshot.py                         # normal run
  python pipeline/scripts/snapshot.py --decision-window-only  # no-op unless <~2h before a decision

Exit code is 0 even when a source fails: the failure is recorded in the
snapshot and the site shows the last good value as stale. Exit code is 1
only if nothing at all could be fetched.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macropricer import storage  # noqa: E402
from macropricer.outcomes import detect_outcome, kalshi_result_move, outcome_record  # noqa: E402
from macropricer.snapshot import Fetchers, capture, in_decision_window, now_utc, publish_futures, store  # noqa: E402
from macropricer.sources import SourceError, fomc_calendar, kalshi, nyfed  # noqa: E402
from macropricer.sources.futures import ManualFileSource  # noqa: E402
from macropricer.timeutil import decision_datetime, to_iso  # noqa: E402


def record_outcomes(meetings, rates, now) -> int:
    path = storage.DATA / "outcomes.jsonl"
    have = {o["decision_date"] for o in storage.read_jsonl(path)}
    tickers = {}
    for f in sorted((storage.DATA / "snapshots").glob("*/*/*.jsonl")):
        for s in storage.read_jsonl(f):
            for ev in s.get("kalshi", {}).get("events", []):
                tickers[ev["meeting_date"]] = ev["event_ticker"]
    new = []
    for m in meetings:
        key = m.decision_date.isoformat()
        if key in have or decision_datetime(m.decision_date) > now or key not in tickers:
            continue  # only meetings we tracked
        o = detect_outcome(m, rates)
        if o is None:
            continue
        try:
            k_move = kalshi_result_move(kalshi.fetch_event_raw(tickers[key]))
        except (SourceError, ValueError):
            k_move = None
        new.append(outcome_record(o, k_move, to_iso(now)))
    return storage.append_jsonl(path, new)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decision-window-only", action="store_true")
    a = ap.parse_args()
    now = now_utc()

    if a.decision_window_only:
        try:
            meetings = fomc_calendar.fetch_meetings()
        except SourceError as e:
            print(f"calendar unavailable ({e}); skipping decision-window run")
            return 0
        if not in_decision_window(meetings, now):
            print("not in a decision window; nothing to do")
            return 0

    fut_file = os.environ.get("FUTURES_FILE")
    fetch = Fetchers(
        kalshi=kalshi.fetch_decision_events,
        effr=lambda: nyfed.fetch_effr(40),
        meetings=fomc_calendar.fetch_meetings,
        futures=ManualFileSource(fut_file).quotes if fut_file else None,
    )
    rec, side = capture(fetch, now, storage.REPO_ROOT / "views", include_futures=publish_futures())
    counts = store(rec, side)
    if side["meetings"] and side["rates"]:
        counts["outcomes"] = record_outcomes(side["meetings"], side["rates"], now)
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write("captured=true\n")
    print(f"snapshot {rec['captured_at']}: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    for key in ("kalshi", "effr", "fomc_calendar", "futures"):
        r = rec[key]
        print(f"  {key}: {'ok' if r.get('ok') else 'FAILED - ' + str(r.get('error'))}")
    return 0 if (rec["kalshi"]["ok"] or rec["effr"]["ok"]) else 1


if __name__ == "__main__":
    sys.exit(main())
