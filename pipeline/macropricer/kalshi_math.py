"""Kalshi FOMC decision event -> probabilities and expected move.

Uses bid/ask midpoints, never the last trade. A missing side is bounded by
the price limits (no bid -> 0, no ask -> 1); the resulting midpoint is
flagged and its half-spread is large, which widens the friction band rather
than hiding the problem. Empty or crossed books make the event incomplete:
no expected move is reported for it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config
from .models import KalshiEventQuote, OutcomeQuote

OK = "ok"
WIDE = "wide"
NO_BID = "one_sided_no_bid"
NO_ASK = "one_sided_no_ask"
EMPTY = "empty"
CROSSED = "crossed"
LOCKED = "locked"


def parse_outcome_move(ticker: str, sub_title: str, extra_bp: int = config.OPEN_BUCKET_EXTRA_BP) -> tuple[int, bool]:
    """Outcome size in bp for a KXFEDDECISION market, and whether it is open-ended.

    Tickers end in C<n> (cut) or H<n> (hike); H0 is "no change". Open-ended
    buckets are recognised from the subtitle (e.g. "Hike >25bps") and valued
    at threshold + extra_bp. Anything unrecognised raises rather than guessing.
    """
    suffix = ticker.rsplit("-", 1)[-1]
    m = re.fullmatch(r"([CH])(\d+)", suffix)
    if not m:
        raise ValueError(f"unrecognised outcome ticker {ticker!r}")
    sign = -1 if m.group(1) == "C" else 1
    n = int(m.group(2))
    text = sub_title.lower()

    if n == 0:
        if "maintain" not in text and "no change" not in text and "hold" not in text:
            raise ValueError(f"{ticker!r}: H0/C0 but subtitle {sub_title!r}")
        return 0, False

    open_m = re.search(r"(?:>|more than)\s*(\d+)", text)
    if open_m:
        threshold = int(open_m.group(1))
        return sign * (threshold + extra_bp), True

    num = re.search(r"(\d+)\s*bp", text)
    if not num or int(num.group(1)) != n:
        raise ValueError(f"{ticker!r}: subtitle {sub_title!r} does not match size {n}")
    word = "cut" if sign < 0 else "hike"
    if word not in text:
        raise ValueError(f"{ticker!r}: subtitle {sub_title!r} does not say {word!r}")
    return sign * n, False


@dataclass
class OutcomeMid:
    quote: OutcomeQuote
    mid: float | None
    half_spread: float | None  # dollars = probability units
    flags: list[str]

    @property
    def usable(self) -> bool:
        return self.mid is not None


def outcome_mid(q: OutcomeQuote, wide: float = config.WIDE_SPREAD_DOLLARS) -> OutcomeMid:
    bid, ask = q.yes_bid, q.yes_ask
    if bid is None and ask is None:
        return OutcomeMid(q, None, None, [EMPTY])
    if bid is not None and ask is not None and bid > ask:
        return OutcomeMid(q, None, None, [CROSSED])
    flags: list[str] = []
    if bid is None:
        bid = 0.0
        flags.append(NO_BID)
    if ask is None:
        ask = 1.0
        flags.append(NO_ASK)
    spread = ask - bid
    if spread == 0:
        flags.append(LOCKED)
    if spread >= wide - 1e-12:
        flags.append(WIDE)
    return OutcomeMid(q, (bid + ask) / 2, spread / 2, flags or [OK])


@dataclass
class KalshiImplied:
    event_ticker: str
    outcomes: list[OutcomeMid]
    complete: bool
    raw_sum: float | None = None
    probabilities: dict[str, float] = field(default_factory=dict)  # ticker -> normalized
    expected_move_bp: float | None = None
    issues: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)

    def sensitivity(self, ticker: str) -> float:
        """d(expected move in bp) / d(mid of this outcome), after normalization."""
        o = next(o for o in self.outcomes if o.quote.ticker == ticker)
        return (o.quote.move_bp - self.expected_move_bp) / self.raw_sum


def implied_distribution(event: KalshiEventQuote) -> KalshiImplied:
    mids = [outcome_mid(q) for q in event.outcomes]
    res = KalshiImplied(event.event_ticker, mids, complete=True)

    if not event.mutually_exclusive:
        res.complete = False
        res.issues.append("event is not flagged mutually exclusive by Kalshi")
    if not mids:
        res.complete = False
        res.issues.append("event has no outcome markets")
    for o in mids:
        bad = [f for f in o.flags if f not in (OK, LOCKED)]
        if bad:
            res.issues.append(f"{o.quote.ticker}: {', '.join(bad)}")
        if not o.usable:
            res.complete = False
        if o.quote.open_ended:
            res.assumptions.append(
                f"{o.quote.label!r} valued at {o.quote.move_bp:+d} bp (open-ended bucket)"
            )
    if not res.complete:
        return res

    raw_sum = sum(o.mid for o in mids)
    if raw_sum <= 0:
        res.complete = False
        res.issues.append("midpoints sum to zero")
        return res
    res.raw_sum = raw_sum
    res.probabilities = {o.quote.ticker: o.mid / raw_sum for o in mids}
    res.expected_move_bp = sum(res.probabilities[o.quote.ticker] * o.quote.move_bp for o in mids)
    return res
