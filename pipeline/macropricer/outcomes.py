"""Record what the FOMC actually decided.

Primary source: the target range in the NY Fed EFFR data, compared between
the decision date and the first published fixing on/after the effective date.
Cross-check: the Kalshi decision event's settled result, when available. A
disagreement is recorded with both values and flagged; nothing is overridden.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import Meeting, RateObservation


@dataclass
class Outcome:
    meeting: Meeting
    target_before: tuple[float, float]
    target_after: tuple[float, float]
    before_date: str
    after_date: str

    @property
    def move_bp(self) -> int:
        lo = round((self.target_after[0] - self.target_before[0]) * 100)
        hi = round((self.target_after[1] - self.target_before[1]) * 100)
        if lo != hi:
            raise ValueError(f"range bounds moved differently ({lo} vs {hi} bp)")
        return hi


def detect_outcome(meeting: Meeting, rates: list[RateObservation]) -> Outcome | None:
    """None until both the pre-decision and post-effective fixings are published."""
    by_date = sorted(rates, key=lambda r: r.date)
    before = [r for r in by_date if r.date <= meeting.decision_date]
    after = [r for r in by_date if r.date >= meeting.effective_date]
    if not before or not after:
        return None
    b, a = before[-1], after[0]
    if (meeting.decision_date - b.date).days > 4:
        return None  # gap in data; do not guess
    return Outcome(meeting, (b.target_low, b.target_high), (a.target_low, a.target_high),
                   b.date.isoformat(), a.date.isoformat())


def kalshi_result_move(event: dict) -> int | None:
    """Move in bp of the outcome Kalshi settled Yes, from a raw /events payload."""
    from .kalshi_math import parse_outcome_move

    winners = [m for m in event.get("markets", []) if m.get("result") == "yes"]
    if len(winners) != 1:
        return None
    m = winners[0]
    move, open_ended = parse_outcome_move(m["ticker"], m.get("yes_sub_title") or "")
    return None if open_ended else move


def outcome_record(o: Outcome, kalshi_move: int | None, recorded_at: str) -> dict:
    rec = {
        "decision_date": o.meeting.decision_date.isoformat(),
        "effective_date": o.meeting.effective_date.isoformat(),
        "target_before": list(o.target_before),
        "target_after": list(o.target_after),
        "before_fixing_date": o.before_date,
        "after_fixing_date": o.after_date,
        "move_bp": o.move_bp,
        "source": "NY Fed EFFR data (target range)",
        "kalshi_settled_move_bp": kalshi_move,
        "recorded_at": recorded_at,
        "flags": [],
    }
    if kalshi_move is not None and kalshi_move != o.move_bp:
        rec["flags"].append("kalshi_settlement_disagrees")
    if kalshi_move is None:
        rec["flags"].append("kalshi_settlement_unavailable_or_open_ended")
    return rec
