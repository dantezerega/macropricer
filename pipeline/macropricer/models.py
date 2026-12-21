"""Plain data records shared by sources and math. No I/O here."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

ZQ_MONTH_CODES = "FGHJKMNQUVXZ"  # Jan..Dec


@dataclass(frozen=True)
class Meeting:
    """A scheduled FOMC meeting. The decision is announced on ``decision_date``
    at 2:00 p.m. ET and takes effect the next calendar day."""

    start_date: date
    decision_date: date
    has_sep: bool = False

    @property
    def effective_date(self) -> date:
        return self.decision_date + timedelta(days=1)

    @property
    def month(self) -> tuple[int, int]:
        return (self.decision_date.year, self.decision_date.month)


@dataclass(frozen=True)
class RateObservation:
    """One published EFFR fixing with the target range in force that day."""

    date: date
    effr: float  # percent
    target_low: float  # percent
    target_high: float  # percent
    source: str


@dataclass(frozen=True)
class FuturesQuote:
    """One fed funds futures price for a contract month."""

    year: int
    month: int
    price: float
    as_of: datetime
    source: str
    kind: str  # "settlement", "delayed_last", or "manual"

    @property
    def contract(self) -> str:
        return f"ZQ{ZQ_MONTH_CODES[self.month - 1]}{self.year % 100:02d}"


def parse_zq_contract(code: str) -> tuple[int, int]:
    """'ZQF27' -> (2027, 1). Two-digit years are taken as 20xx."""
    code = code.strip().upper()
    if len(code) != 5 or not code.startswith("ZQ"):
        raise ValueError(f"not a ZQ contract code: {code!r}")
    letter, yy = code[2], code[3:]
    if letter not in ZQ_MONTH_CODES or not yy.isdigit():
        raise ValueError(f"not a ZQ contract code: {code!r}")
    return 2000 + int(yy), ZQ_MONTH_CODES.index(letter) + 1


@dataclass(frozen=True)
class OutcomeQuote:
    """Top of book for one Kalshi outcome market. ``None`` means no order on
    that side (Kalshi reports such a side with size 0)."""

    ticker: str
    label: str
    move_bp: int  # outcome size used in expected-move math
    open_ended: bool
    yes_bid: float | None
    yes_ask: float | None
    yes_bid_size: float
    yes_ask_size: float
    last_price: float | None
    volume: float
    open_interest: float
    rules_primary: str
    rules_secondary: str


@dataclass(frozen=True)
class KalshiEventQuote:
    """All outcomes of one Kalshi FOMC decision event, captured at ``as_of``."""

    event_ticker: str
    meeting_date: date
    close_time: datetime
    as_of: datetime
    outcomes: tuple[OutcomeQuote, ...]
    mutually_exclusive: bool
    notes: tuple[str, ...] = field(default_factory=tuple)
