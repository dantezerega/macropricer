"""SYNTHETIC worked example for the Methodology page.

Every input is made up. The numbers are computed with the same pipeline code
the live site uses, so the page shows the real method on fake data. Output:
web/lib/worked-example.json.

  python pipeline/scripts/make_methodology_example.py
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macropricer import config  # noqa: E402
from macropricer.compare import compare  # noqa: E402
from macropricer.friction import friction_band  # noqa: E402
from macropricer.futures_math import implied_path  # noqa: E402
from macropricer.kalshi_math import implied_distribution  # noqa: E402
from macropricer.models import FuturesQuote, KalshiEventQuote, Meeting, OutcomeQuote, RateObservation  # noqa: E402
from macropricer.timeutil import to_iso  # noqa: E402

UTC = timezone.utc
SRC = "SYNTHETIC EXAMPLE"
OUT = Path(__file__).resolve().parents[2] / "web" / "lib" / "worked-example.json"

# A hypothetical meeting on the 9th of a 30-day month, with no meeting the month after.
MEETING = Meeting(date(2030, 6, 8), date(2030, 6, 9))
SCHEDULE = [MEETING, Meeting(date(2030, 7, 30), date(2030, 7, 31))]
AS_OF = datetime(2030, 6, 1, 15, 0, tzinfo=UTC)
EFFR = RateObservation(date(2030, 5, 31), 4.14, 4.00, 4.25, SRC)
FUT_PRICE = 95.775  # hypothetical June contract price
BOOK = [  # (ticker suffix, label, move, open-ended, bid, ask)
    ("C26", "Cut >25bps", -50, True, None, 0.01),
    ("C25", "Cut 25bps", -25, False, 0.01, 0.02),
    ("H0", "Fed maintains rate", 0, False, 0.51, 0.53),
    ("H25", "Hike 25bps", 25, False, 0.44, 0.46),
    ("H26", "Hike >25bps", 50, True, 0.01, 0.02),
]


def r(x: float | None, nd: int = 4) -> float | None:
    return None if x is None else round(x, nd)


def main() -> None:
    outs = tuple(
        OutcomeQuote(f"EXAMPLE-{t}", label, move, oe, bid, ask, 100.0 if bid else 0.0, 100.0, None, 0.0, 0.0, "", "")
        for t, label, move, oe, bid, ask in BOOK
    )
    close = datetime(2030, 6, 9, 17, 55, tzinfo=UTC)
    event = KalshiEventQuote("EXAMPLE", MEETING.decision_date, close, AS_OF, outs, True, (SRC,))
    k = implied_distribution(event)

    # Realized fixings for the days before AS_OF in June (synthetic, flat at EFFR).
    realized = {AS_OF.date() - timedelta(days=i): EFFR.effr for i in range(1, 3)}
    quotes = {(2030, 6): FuturesQuote(2030, 6, FUT_PRICE, AS_OF, SRC, "manual")}
    fut = implied_path(SCHEDULE, quotes, EFFR, AS_OF.date(), realized)[0]
    band = friction_band(k, fut)
    c = compare(k, AS_OF, fut)

    doc = {
        "example_kind": "synthetic",
        "label": "SYNTHETIC EXAMPLE: every input is made up",
        "meeting": {"decision_date": MEETING.decision_date.isoformat(), "day": MEETING.decision_date.day, "days_in_month": 30},
        "as_of": to_iso(AS_OF),
        "effr": EFFR.effr,
        "kalshi": {
            "rows": [
                {"label": o.quote.label, "move_bp": o.quote.move_bp, "open_ended": o.quote.open_ended,
                 "bid": o.quote.yes_bid, "ask": o.quote.yes_ask, "mid": r(o.mid), "half_spread": r(o.half_spread),
                 "flags": o.flags, "probability": r(k.probabilities.get(o.quote.ticker))}
                for o in k.outcomes
            ],
            "raw_sum": r(k.raw_sum),
            "expected_move_bp": r(k.expected_move_bp),
        },
        "futures": {
            "contract": fut.contract, "price": FUT_PRICE, "method": fut.method,
            "average_rate": r(100 - FUT_PRICE), "r_pre": r(fut.r_pre), "r_post": r(fut.r_post),
            "move_bp": r(fut.move_bp), "amplification": r(fut.amplification), "steps": fut.steps,
        },
        "band": {
            "kalshi_spread_bp": r(band.kalshi_spread_bp), "kalshi_fee_bp": r(band.kalshi_fee_bp),
            "futures_tick_bp": r(band.futures_tick_bp), "total_bp": r(band.total_bp),
            "rows": [{"label": next(o.quote.label for o in k.outcomes if o.quote.ticker == row.ticker),
                      "sensitivity_bp": r(row.sensitivity_bp, 2), "half_spread": r(row.half_spread),
                      "fee": r(row.fee), "spread_bp": r(row.spread_bp), "fee_bp": r(row.fee_bp)} for row in band.rows],
        },
        "comparison": {"status": c.status, "gap_bp": r(c.gap_bp), "label": c.label},
        "assumptions": {"fee_coef": config.KALSHI_TAKER_FEE_COEF, "fee_verified": config.KALSHI_FEE_VERIFIED,
                        "tick": config.ZQ_TICK, "tick_verified": config.ZQ_TICK_VERIFIED,
                        "open_bucket_extra_bp": config.OPEN_BUCKET_EXTRA_BP,
                        "late_month_amplification": config.LATE_MONTH_AMPLIFICATION,
                        "pairing_window_seconds": config.PAIRING_WINDOW_SECONDS},
    }
    OUT.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT}: Kalshi {doc['kalshi']['expected_move_bp']} bp, futures {doc['futures']['move_bp']} bp, "
          f"gap {doc['comparison']['gap_bp']} bp, band {doc['band']['total_bp']} bp, {c.label}")


if __name__ == "__main__":
    main()
