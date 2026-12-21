"""Headline comparison: Kalshi expected move minus futures expected move."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from . import config
from .friction import FrictionBand, friction_band
from .futures_math import MeetingImplied
from .kalshi_math import KalshiImplied
from .timeutil import seconds_apart

WITHIN = "within frictions"
EXCEEDS = "exceeds frictions"


@dataclass
class Comparison:
    status: str  # "ok", "not_comparable", "incomplete"
    kalshi_move_bp: float | None
    futures_move_bp: float | None
    gap_bp: float | None
    band: FrictionBand | None
    label: str | None
    kalshi_as_of: datetime
    futures_as_of: datetime | None
    seconds_apart: float | None
    reasons: list[str] = field(default_factory=list)


def compare(
    kalshi: KalshiImplied,
    kalshi_as_of: datetime,
    futures: MeetingImplied,
    window_seconds: float = config.PAIRING_WINDOW_SECONDS,
) -> Comparison:
    fut_as_of = futures.quote_as_of
    apart = seconds_apart(kalshi_as_of, fut_as_of) if fut_as_of else None
    c = Comparison(
        status="ok",
        kalshi_move_bp=kalshi.expected_move_bp,
        futures_move_bp=futures.move_bp,
        gap_bp=None,
        band=None,
        label=None,
        kalshi_as_of=kalshi_as_of,
        futures_as_of=fut_as_of,
        seconds_apart=apart,
    )
    if not kalshi.complete or kalshi.expected_move_bp is None:
        c.status = "incomplete"
        c.reasons.append("Kalshi book incomplete: " + "; ".join(kalshi.issues))
    if futures.move_bp is None:
        c.status = "incomplete"
        c.reasons.append("futures leg not computed: " + ", ".join(futures.flags))
    if c.status == "incomplete":
        return c

    c.gap_bp = kalshi.expected_move_bp - futures.move_bp
    c.band = friction_band(kalshi, futures)
    if apart is None or apart > window_seconds:
        c.status = "not_comparable"
        c.reasons.append(
            f"quotes captured {apart / 60:.0f} min apart; limit is {window_seconds / 60:.0f} min"
        )
        return c
    c.label = EXCEEDS if abs(c.gap_bp) > c.band.total_bp else WITHIN
    return c
