"""Kalshi quotes at a past moment, from 1-minute candlesticks.

https://docs.kalshi.com/api-reference/market/get-market-candlesticks

Candlesticks carry the yes bid/ask at the end of each minute but not the
sizes, so an empty side can only be recognised by its price: a bid of 0.00
is treated as no bid and an ask of 1.00 as no ask. Minutes without changes
may be omitted, so we take the latest candle at or before the target time
within a lookback window.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from ..models import KalshiEventQuote, OutcomeQuote
from ..timeutil import UTC
from . import SourceError
from .http import get_json
from .kalshi import BASE_URL, DECISION_SERIES, parse_market


def _price(side: dict | None) -> float | None:
    if not side or side.get("close_dollars") in (None, ""):
        return None
    return float(side["close_dollars"])


def quote_at(
    live_outcome: OutcomeQuote,
    at: datetime,
    lookback: timedelta = timedelta(hours=3),
    series: str = DECISION_SERIES,
    base_url: str = BASE_URL,
) -> tuple[OutcomeQuote, datetime]:
    start, end = int((at - lookback).timestamp()), int(at.timestamp())
    data = get_json(
        f"{base_url}/series/{series}/markets/{live_outcome.ticker}/candlesticks",
        params={"start_ts": start, "end_ts": end, "period_interval": 1},
    )
    candles = [c for c in data.get("candlesticks", []) if c["end_period_ts"] <= end]
    if not candles:
        raise SourceError(f"{live_outcome.ticker}: no candle in the {lookback} before {at}")
    c = max(candles, key=lambda c: c["end_period_ts"])
    bid, ask = _price(c.get("yes_bid")), _price(c.get("yes_ask"))
    bid = None if bid is None or bid <= 0.0 else bid
    ask = None if ask is None or ask >= 1.0 else ask
    q = OutcomeQuote(
        ticker=live_outcome.ticker,
        label=live_outcome.label,
        move_bp=live_outcome.move_bp,
        open_ended=live_outcome.open_ended,
        yes_bid=bid,
        yes_ask=ask,
        yes_bid_size=float("nan"),  # not provided by candlesticks
        yes_ask_size=float("nan"),
        last_price=None,
        volume=float(c.get("volume_fp") or 0),
        open_interest=float(c.get("open_interest_fp") or 0),
        rules_primary=live_outcome.rules_primary,
        rules_secondary=live_outcome.rules_secondary,
    )
    return q, datetime.fromtimestamp(c["end_period_ts"], UTC)


def event_at(live: KalshiEventQuote, at: datetime) -> KalshiEventQuote:
    """Rebuild an event's book as of ``at`` (each outcome's latest candle at or
    before ``at``; the oldest candle used is recorded in notes)."""
    rows = [quote_at(o, at) for o in live.outcomes]
    oldest = min(t for _, t in rows)
    return KalshiEventQuote(
        event_ticker=live.event_ticker,
        meeting_date=live.meeting_date,
        close_time=live.close_time,
        as_of=at,
        outcomes=tuple(q for q, _ in rows),
        mutually_exclusive=live.mutually_exclusive,
        notes=live.notes
        + (
            "reconstructed from 1-minute candlesticks (no sizes)",
            f"oldest candle used ends {oldest.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        ),
    )


__all__ = ["event_at", "quote_at", "parse_market"]
