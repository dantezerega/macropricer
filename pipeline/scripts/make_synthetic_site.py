"""Generate SYNTHETIC site data for previewing the full-comparison state.

Every number here is made up. Output goes to web/lib/synthetic/site.json and is
marked "synthetic": true at the top level; the web app refuses it in production.

  python pipeline/scripts/make_synthetic_site.py
"""

from __future__ import annotations

import json
import random
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macropricer import export, storage  # noqa: E402
from macropricer.models import FuturesQuote, KalshiEventQuote, Meeting, OutcomeQuote, RateObservation  # noqa: E402
from macropricer.snapshot import Fetchers, capture, store  # noqa: E402

UTC = timezone.utc
SRC = "SYNTHETIC"
OUT = Path(__file__).resolve().parents[2] / "web" / "lib" / "synthetic"
MEETINGS = [
    Meeting(date(2027, 1, 26), date(2027, 1, 27)),
    Meeting(date(2027, 3, 16), date(2027, 3, 17), True),
    Meeting(date(2027, 4, 27), date(2027, 4, 28)),
    Meeting(date(2027, 6, 8), date(2027, 6, 9), True),
]
LABELS = [("C26", "Cut >25bps"), ("C25", "Cut 25bps"), ("H0", "Fed maintains rate"),
          ("H25", "Hike 25bps"), ("H26", "Hike >25bps")]
MOVES = {"C26": -50, "C25": -25, "H0": 0, "H25": 25, "H26": 50}


def book(event: str, p_hike: float, rng: random.Random, as_of: datetime, mtg: Meeting) -> KalshiEventQuote:
    raw = {"C26": 0.01, "C25": 0.03, "H0": max(0.02, 0.93 - p_hike), "H25": p_hike, "H26": 0.03}
    outs = []
    for code, label in LABELS:
        mid = round(raw[code] * 100) / 100
        half = 0.01
        bid = max(0.0, round(mid - half, 2))
        ask = min(0.99, round(mid + half, 2))
        outs.append(OutcomeQuote(
            ticker=f"{event}-{code}", label=label, move_bp=MOVES[code], open_ended=code.endswith("26"),
            yes_bid=bid if bid > 0 else None, yes_ask=ask,
            yes_bid_size=0.0 if bid <= 0 else float(rng.randint(200, 5000)),
            yes_ask_size=float(rng.randint(200, 5000)),
            last_price=mid, volume=float(rng.randint(10_000, 90_000)), open_interest=float(rng.randint(5_000, 60_000)),
            rules_primary=f"{SRC}: rules text placeholder", rules_secondary=SRC,
        ))
    close = datetime.combine(mtg.decision_date, datetime.min.time(), UTC) + timedelta(hours=18, minutes=59)
    return KalshiEventQuote(event, mtg.decision_date, close, as_of, tuple(outs), True, (SRC,))


def main() -> None:
    rng = random.Random(20270127)
    start = datetime(2027, 1, 4, 14, 7, tzinfo=UTC)
    end = datetime(2027, 1, 14, 21, 37, tzinfo=UTC)
    gap = (datetime(2027, 1, 9, 3, 0, tzinfo=UTC), datetime(2027, 1, 9, 15, 0, tzinfo=UTC))
    effr = [RateObservation(start.date() - timedelta(days=i), 4.14, 4.00, 4.25, SRC) for i in range(1, 8)][::-1]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "data"
        views = Path(tmp) / "views"
        views.mkdir()
        p_hike = 0.58
        fut_feb = 95.73
        t = start
        while t <= end:
            if not (gap[0] <= t < gap[1]):
                p_hike = min(0.80, max(0.40, p_hike + rng.uniform(-0.02, 0.02)))
                fut_feb = round(min(95.82, max(95.70, fut_feb + rng.uniform(-0.01, 0.01))) * 400) / 400
                events = [book(f"SYNTHETIC-{m.decision_date:%y%b}".upper(), max(0.1, p_hike - 0.1 * i), rng, t, m)
                          for i, m in enumerate(MEETINGS)]
                quotes = {
                    (2027, 1): FuturesQuote(2027, 1, round(100 - (27 * 4.14 + 4 * (100 - fut_feb)) / 31, 4), t, SRC, "manual"),
                    (2027, 2): FuturesQuote(2027, 2, fut_feb, t, SRC, "manual"),
                    (2027, 3): FuturesQuote(2027, 3, round(fut_feb - 0.04, 3), t, SRC, "manual"),
                }
                fetch = Fetchers(kalshi=lambda ev=events: ev, effr=lambda: effr, meetings=lambda: MEETINGS,
                                 futures=lambda q=quotes: q)
                rec, side = capture(fetch, t, views, include_futures=True)
                store(rec, side, root)
            t += timedelta(minutes=30) if 12 <= t.hour < 24 else timedelta(hours=1)

        latest = export.build(root, now=end + timedelta(minutes=5), views_dir=views)
        site = root / "site"
        meetings = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((site / "meetings").glob("*.json"))}
        for m in meetings.values():
            m["synthetic"] = True
        track = json.loads((site / "track_record.json").read_text(encoding="utf-8"))
        latest["synthetic"] = True
        latest["code_version"] = SRC
        bundle = {"synthetic": True, "latest": latest, "meetings": meetings, "track_record": track}
        OUT.mkdir(parents=True, exist_ok=True)
        old = OUT / "latest.json"
        if old.exists():
            old.unlink()
        (OUT / "site.json").write_text(json.dumps(bundle, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {OUT / 'site.json'}: {latest['snapshot_count']} synthetic snapshots, {len(meetings)} meetings")

if __name__ == "__main__":
    main()
