"""ALL DATA IN THESE TESTS IS SYNTHETIC. Prices, rates and quotes are made up
to produce hand-checkable numbers; none of it is market data."""

from datetime import date, datetime, timezone

import pytest

from macropricer.models import FuturesQuote, KalshiEventQuote, Meeting, OutcomeQuote, RateObservation

SYNTHETIC = "SYNTHETIC TEST DATA"
T0 = datetime(2027, 1, 4, 15, 0, tzinfo=timezone.utc)


def fq(year, month, price, as_of=T0):
    return FuturesQuote(year, month, price, as_of, SYNTHETIC, "manual")


def spot(effr=4.14, d=date(2027, 1, 1)):
    return RateObservation(d, effr, 4.00, 4.25, SYNTHETIC)


def outcome(ticker, label, move, bid, ask, open_ended=False, bid_size=100.0, ask_size=100.0):
    return OutcomeQuote(
        ticker=ticker, label=label, move_bp=move, open_ended=open_ended,
        yes_bid=bid, yes_ask=ask,
        yes_bid_size=bid_size if bid is not None else 0.0,
        yes_ask_size=ask_size if ask is not None else 0.0,
        last_price=None, volume=0.0, open_interest=0.0,
        rules_primary=SYNTHETIC, rules_secondary=SYNTHETIC,
    )


def event(outcomes, as_of=T0, me=True):
    return KalshiEventQuote(
        event_ticker="SYN-27JAN", meeting_date=date(2027, 1, 27),
        close_time=datetime(2027, 1, 27, 18, 59, tzinfo=timezone.utc),
        as_of=as_of, outcomes=tuple(outcomes), mutually_exclusive=me,
    )


def five_bucket(cut50=(0.00, 0.02), cut25=(0.03, 0.05), hold=(0.39, 0.41), hike25=(0.54, 0.56), hike50=(0.03, 0.05)):
    return [
        outcome("SYN-27JAN-C26", "Cut >25bps", -50, *cut50, open_ended=True),
        outcome("SYN-27JAN-C25", "Cut 25bps", -25, *cut25),
        outcome("SYN-27JAN-H0", "Fed maintains rate", 0, *hold),
        outcome("SYN-27JAN-H25", "Hike 25bps", 25, *hike25),
        outcome("SYN-27JAN-H26", "Hike >25bps", 50, *hike50, open_ended=True),
    ]


@pytest.fixture
def schedule_2027():
    """Meeting dates shaped like the 2027 calendar (dates only; no prices)."""
    days = [(1, 26, 27), (3, 16, 17), (4, 27, 28), (6, 8, 9), (7, 27, 28), (9, 14, 15), (10, 26, 27), (11, 16, 17)]
    return [Meeting(date(2027, m, a), date(2027, m, b)) for m, a, b in days]
