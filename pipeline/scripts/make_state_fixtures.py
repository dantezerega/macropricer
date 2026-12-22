"""SYNTHETIC site exports for checking each display state.

Writes web/tests/fixtures/<state>/ (latest.json, meetings/, track_record.json),
each produced by the real capture -> store -> export path with made-up inputs.
Used only by web/scripts/check-states.mjs against a local dev server.

  python pipeline/scripts/make_state_fixtures.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macropricer import export, storage  # noqa: E402
from macropricer.models import KalshiEventQuote, Meeting, OutcomeQuote, RateObservation  # noqa: E402
from macropricer.snapshot import Fetchers, capture, store  # noqa: E402
from macropricer.sources import SourceError  # noqa: E402

UTC = timezone.utc
SRC = "SYNTHETIC"
OUT = Path(__file__).resolve().parents[2] / "web" / "tests" / "fixtures"
JAN = Meeting(date(2027, 1, 26), date(2027, 1, 27))
MAR = Meeting(date(2027, 3, 16), date(2027, 3, 17))
RATES = [RateObservation(date(2027, 1, 1) - timedelta(days=i), 4.14, 4.00, 4.25, SRC) for i in range(3, 0, -1)]
BOOK = {"C26": (None, 0.01), "C25": (0.02, 0.03), "H0": (0.60, 0.62), "H25": (0.33, 0.35), "H26": (0.01, 0.02)}
LABELS = {"C26": "Cut >25bps", "C25": "Cut 25bps", "H0": "Fed maintains rate", "H25": "Hike 25bps", "H26": "Hike >25bps"}
MOVES = {"C26": -50, "C25": -25, "H0": 0, "H25": 25, "H26": 50}
VIEW = """---
meeting: 2027-01-27
published: 2027-01-20T15:00:00Z
status: paper
---

# SYNTHETIC test file

This file exists only to test how the site displays a view. It is not a trade view.
"""


def event(mtg: Meeting, as_of: datetime, book=BOOK) -> KalshiEventQuote:
    outs = tuple(
        OutcomeQuote(f"SYN-{mtg.decision_date:%y%b}-{c}".upper(), LABELS[c], MOVES[c], c.endswith("26"),
                     bid, ask, 0.0 if bid is None else 500.0, 0.0 if ask is None else 500.0, None,
                     1000.0, 500.0, f"{SRC} rules", SRC)
        for c, (bid, ask) in book.items()
    )
    close = datetime.combine(mtg.decision_date, datetime.min.time(), UTC) + timedelta(hours=18, minutes=59)
    return KalshiEventQuote(f"SYN-{mtg.decision_date:%y%b}".upper(), mtg.decision_date, close, as_of, outs, True, (SRC,))


def fetchers(events=None, kalshi_fail=False):
    def k():
        if kalshi_fail:
            raise SourceError("HTTP 503 (synthetic failure)")
        return events
    return Fetchers(kalshi=k, effr=lambda: RATES, meetings=lambda: [JAN, MAR])


def build(name: str, steps, now: datetime, view: bool = False, outcome: dict | None = None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root, views = Path(tmp) / "data", Path(tmp) / "views"
        views.mkdir()
        if view:
            (views / "2027-01-fomc.md").write_text(VIEW, encoding="utf-8")
        for t, fetch in steps:
            rec, side = capture(fetch, t, views, False)
            if view:
                rec["run"] = {"id": "0", "url": "https://github.com/example/synthetic/actions/runs/0"}
            store(rec, side, root)
        if outcome:
            storage.append_jsonl(root / "outcomes.jsonl", [outcome])
        export.build(root, now=now, views_dir=views)
        dest = OUT / name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(root / "site", dest)
        for f in dest.rglob("*.json"):
            d = json.loads(f.read_text(encoding="utf-8"))
            d["synthetic"] = True
            f.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{name}: written")


def main() -> None:
    t0 = datetime(2027, 1, 4, 15, 0, tzinfo=UTC)
    series = [(t0 + timedelta(minutes=30 * i), fetchers([event(JAN, t0 + timedelta(minutes=30 * i)),
                                                        event(MAR, t0 + timedelta(minutes=30 * i))])) for i in range(6)]
    # Collection gap of 6 h, then two more.
    series += [(t0 + timedelta(hours=9 + i), fetchers([event(JAN, t0 + timedelta(hours=9 + i)),
                                                       event(MAR, t0 + timedelta(hours=9 + i))])) for i in range(2)]
    last = series[-1][0]

    build("fresh", series, now=last + timedelta(minutes=5))
    # Same shape, captured weeks earlier: the browser should label it stale at view time.
    old0 = datetime(2026, 11, 2, 15, 0, tzinfo=UTC)
    old = [(old0 + timedelta(minutes=30 * i), fetchers([event(JAN, old0 + timedelta(minutes=30 * i))])) for i in range(3)]
    build("stale", old, now=old0 + timedelta(hours=1, minutes=5))
    build("failed-source", series + [(last + timedelta(minutes=30), fetchers(kalshi_fail=True))],
          now=last + timedelta(minutes=35))
    empty_book = dict(BOOK, H25=(None, None))
    build("missing-quote", series[:-1] + [(last, fetchers([event(JAN, last, empty_book), event(MAR, last)]))],
          now=last + timedelta(minutes=5))
    build("one-snapshot", series[:1], now=t0 + timedelta(minutes=5))
    build("zero-history", [(t0, fetchers(kalshi_fail=True))], now=t0 + timedelta(minutes=5))
    # A decided meeting with a view captured before it, and a recorded outcome.
    pre = datetime(2027, 1, 27, 18, 50, tzinfo=UTC)
    decided = series + [(pre, fetchers([event(JAN, pre), event(MAR, pre)])),
                        (pre + timedelta(hours=1), fetchers([event(MAR, pre + timedelta(hours=1))]))]
    build("decided", decided, now=pre + timedelta(days=2), view=True,
          outcome={"decision_date": "2027-01-27", "move_bp": 25, "target_before": [4.0, 4.25],
                   "target_after": [4.25, 4.5], "source": "NY Fed EFFR data (target range), SYNTHETIC", "flags": []})


if __name__ == "__main__":
    main()
