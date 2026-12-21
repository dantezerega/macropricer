"""Kalshi public market data (no authentication).

Docs: https://docs.kalshi.com/getting_started/api_environments
      https://docs.kalshi.com/getting_started/quick_start_market_data
Responses are cached by Kalshi and can lag the exchange by several seconds.
"""

from __future__ import annotations

from datetime import datetime

from ..kalshi_math import parse_outcome_move
from ..models import KalshiEventQuote, OutcomeQuote
from ..timeutil import UTC, parse_utc
from . import SourceError
from .http import get_json

BASE_URL = "https://external-api.kalshi.com/trade-api/v2"
DECISION_SERIES = "KXFEDDECISION"


def _f(x) -> float | None:
    return None if x in (None, "") else float(x)


def parse_market(m: dict) -> OutcomeQuote:
    bid_size = _f(m.get("yes_bid_size_fp")) or 0.0
    ask_size = _f(m.get("yes_ask_size_fp")) or 0.0
    label = m.get("yes_sub_title") or m.get("subtitle") or ""
    move, open_ended = parse_outcome_move(m["ticker"], label)
    return OutcomeQuote(
        ticker=m["ticker"],
        label=label,
        move_bp=move,
        open_ended=open_ended,
        # Kalshi reports an empty side as price 0 (bid) / 1 (ask) with size 0.
        yes_bid=_f(m.get("yes_bid_dollars")) if bid_size > 0 else None,
        yes_ask=_f(m.get("yes_ask_dollars")) if ask_size > 0 else None,
        yes_bid_size=bid_size,
        yes_ask_size=ask_size,
        last_price=_f(m.get("last_price_dollars")),
        volume=_f(m.get("volume_fp")) or 0.0,
        open_interest=_f(m.get("open_interest_fp")) or 0.0,
        rules_primary=m.get("rules_primary", ""),
        rules_secondary=m.get("rules_secondary", ""),
    )


def parse_event(e: dict, as_of: datetime) -> KalshiEventQuote:
    markets = [m for m in e.get("markets", []) if m.get("status") == "active"]
    if not markets:
        raise SourceError(f"{e.get('event_ticker')}: no active markets")
    strike = parse_utc(e["strike_date"])
    closes = {parse_utc(m["close_time"]) for m in markets}
    notes = []
    if len(closes) > 1:
        notes.append("outcome markets have different close times; using the earliest")
    return KalshiEventQuote(
        event_ticker=e["event_ticker"],
        meeting_date=strike.date(),  # strike_date is 19:00Z / 18:00Z = 2 p.m. ET, same calendar day
        close_time=min(closes),
        as_of=as_of,
        outcomes=tuple(parse_market(m) for m in markets),
        mutually_exclusive=bool(e.get("mutually_exclusive")),
        notes=tuple(notes),
    )


def fetch_event_raw(event_ticker: str, base_url: str = BASE_URL) -> dict:
    """Raw event with nested markets (including settled ones), for outcome checks."""
    data = get_json(f"{base_url}/events/{event_ticker}", params={"with_nested_markets": "true"})
    ev = data.get("event")
    if ev is None:
        raise SourceError(f"{event_ticker}: response missing 'event'")
    if "markets" not in ev and "markets" in data:
        ev = {**ev, "markets": data["markets"]}
    return ev


def fetch_decision_events(base_url: str = BASE_URL) -> list[KalshiEventQuote]:
    as_of = datetime.now(UTC)
    data = get_json(
        f"{base_url}/events",
        params={"series_ticker": DECISION_SERIES, "status": "open", "with_nested_markets": "true"},
    )
    events = data.get("events")
    if events is None:
        raise SourceError("Kalshi events response missing 'events'")
    return sorted((parse_event(e, as_of) for e in events), key=lambda ev: ev.meeting_date)
