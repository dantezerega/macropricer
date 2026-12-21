"""Friction band: how big a gap could exist without anyone being able to
trade it away at a profit, in bp of expected move.

Three components, each converted to bp of expected move:

1. Kalshi spread. Valuing each outcome at its bid or ask instead of its mid
   moves the normalized expected move E by about
       sum_i |dE/dm_i| * half_spread_i,   dE/dm_i = (move_i - E) / S
   where S is the raw sum of midpoints.
2. Kalshi fee. Taker fee per contract = coef * P * (1 - P), treated like extra
   half-spread on each outcome, with the same sensitivities. Cent rounding
   per order is ignored (it matters only for tiny orders).
3. One futures tick. ZQ_TICK price points is ZQ_TICK * 100 bp of the
   contract's average rate; the same-month method multiplies that by
   N / (N - d) when solving for r_post.

This is a first-order band. It ignores capital lockup, margin, risk premia
and settlement basis. Those are discussed on the methodology page but not
priced here.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import config
from .futures_math import MeetingImplied
from .kalshi_math import KalshiImplied


def kalshi_taker_fee(price: float, coef: float = config.KALSHI_TAKER_FEE_COEF) -> float:
    """Fee per contract in dollars, before rounding."""
    return coef * price * (1.0 - price)


@dataclass
class FrictionRow:
    ticker: str
    move_bp: int
    mid: float
    half_spread: float
    fee: float
    sensitivity_bp: float  # |dE/dm|, bp per 1.00 of probability
    spread_bp: float
    fee_bp: float


@dataclass
class FrictionBand:
    kalshi_spread_bp: float
    kalshi_fee_bp: float
    futures_tick_bp: float
    rows: list[FrictionRow] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def total_bp(self) -> float:
        return self.kalshi_spread_bp + self.kalshi_fee_bp + self.futures_tick_bp


def friction_band(
    kalshi: KalshiImplied,
    futures: MeetingImplied,
    tick: float = config.ZQ_TICK,
    fee_coef: float = config.KALSHI_TAKER_FEE_COEF,
) -> FrictionBand:
    if not kalshi.complete or kalshi.expected_move_bp is None:
        raise ValueError("Kalshi distribution incomplete; no band")
    if futures.amplification is None:
        raise ValueError("futures leg not computed; no band")

    rows = []
    for o in kalshi.outcomes:
        sens = abs(kalshi.sensitivity(o.quote.ticker))
        fee = kalshi_taker_fee(o.mid, fee_coef)
        rows.append(
            FrictionRow(
                ticker=o.quote.ticker,
                move_bp=o.quote.move_bp,
                mid=o.mid,
                half_spread=o.half_spread,
                fee=fee,
                sensitivity_bp=sens,
                spread_bp=sens * o.half_spread,
                fee_bp=sens * fee,
            )
        )
    band = FrictionBand(
        kalshi_spread_bp=sum(r.spread_bp for r in rows),
        kalshi_fee_bp=sum(r.fee_bp for r in rows),
        futures_tick_bp=tick * 100 * futures.amplification,
        rows=rows,
    )
    if not config.KALSHI_FEE_VERIFIED:
        band.notes.append("Kalshi fee coefficient not yet verified against the official fee schedule")
    if not config.ZQ_TICK_VERIFIED:
        band.notes.append("ZQ tick not yet verified against the CME contract specification")
    return band
