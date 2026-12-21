"""Fed funds futures -> expected move at each FOMC meeting.

A ZQ contract settles on 100 minus the average daily EFFR over its calendar
month (weekends and holidays carry the prior business day's rate). So:

    avg = 100 - price
    avg = (d * r_pre + (N - d) * r_post) / N
    r_post = (N * avg - d * r_pre) / (N - d)

where d is the number of days in the month at the pre-meeting rate. The new
rate takes effect the day after the decision, so d = the decision day of month.

Method rule (applied per meeting, in date order):
  * "next_month": if the meeting is late in the month (N / (N - d) above
    LATE_MONTH_AMPLIFICATION, or d == N) and the next month has no scheduled
    meeting, r_post = 100 - price of the next month's contract.
  * "same_month": otherwise, solve the formula above. Its noise is amplified
    by N / (N - d), which we report.
  r_pre for the first meeting is the latest published EFFR. Each later
  meeting's r_pre is the previous meeting's r_post (chaining). Days of the
  current month that have already happened use realized EFFR fixings.

The move is in EFFR terms. Comparing it with Kalshi (which settles on the
target range) assumes the EFFR-to-range spread does not change at the meeting.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

from . import config
from .models import FuturesQuote, Meeting, RateObservation
from .timeutil import days_in_month, next_month


class MissingData(Exception):
    """Raised instead of filling in a value we do not have."""


def implied_average_rate(price: float) -> float:
    """Implied average EFFR for the contract month, in percent."""
    return 100.0 - price


def month_average(d: int, n: int, r_pre: float, r_post: float) -> float:
    """Average rate for an N-day month with a change effective after day d."""
    return (d * r_pre + (n - d) * r_post) / n


def solve_r_post(avg: float, pre_sum: float, d: int, n: int) -> float:
    """r_post given the month average and the sum of daily rates on days 1..d.

    With a constant pre-meeting rate, pre_sum = d * r_pre.
    """
    if not 0 <= d < n:
        raise ValueError(f"need 0 <= d < N, got d={d}, N={n}")
    return (n * avg - pre_sum) / (n - d)


def amplification(d: int, n: int) -> float:
    """How much one unit of price error moves r_post under the same-month method."""
    return n / (n - d)


def two_outcome_probabilities(move_bp: float, step_bp: float = 25.0) -> dict[int, float]:
    """Split an expected move across the two adjacent multiples of step_bp.

    This is an assumption, not something a single futures price tells you: one
    price pins down only the mean.
    """
    lo = math.floor(move_bp / step_bp) * step_bp
    p_hi = (move_bp - lo) / step_bp
    if abs(p_hi) < 1e-12:
        return {int(lo): 1.0}
    return {int(lo): 1.0 - p_hi, int(lo + step_bp): p_hi}


@dataclass
class MeetingImplied:
    meeting: Meeting
    method: str | None  # "same_month", "next_month", or None if not computable
    r_pre: float | None
    r_post: float | None
    move_bp: float | None
    contract: str | None
    quote_as_of: object | None
    amplification: float | None  # bp of r_post per bp of price error
    alternative_move_bp: float | None = None  # same-month estimate when next_month is primary
    flags: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)  # human-readable working


def _pre_meeting_sum(
    year: int,
    month: int,
    d: int,
    r_pre: float,
    as_of: date,
    realized: dict[date, float],
) -> tuple[float, int]:
    """Sum of daily rates on days 1..d. Days before ``as_of`` use realized
    fixings (carrying the last business day forward over weekends/holidays);
    later days use r_pre. Returns (sum, number of realized days)."""
    total = 0.0
    n_realized = 0
    known = sorted(realized)
    for day in range(1, d + 1):
        t = date(year, month, day)
        if t < as_of:
            prior = [k for k in known if k <= t]
            if not prior or (t - prior[-1]).days > 4:
                raise MissingData(f"no EFFR fixing for {t} or the 4 days before it")
            total += realized[prior[-1]]
            n_realized += 1
        else:
            total += r_pre
    return total, n_realized


def implied_path(
    meetings: list[Meeting],
    quotes: dict[tuple[int, int], FuturesQuote],
    spot: RateObservation,
    as_of: date,
    realized: dict[date, float] | None = None,
    late_threshold: float = config.LATE_MONTH_AMPLIFICATION,
) -> list[MeetingImplied]:
    """Expected move at each scheduled meeting with decision_date >= as_of.

    ``meetings`` should be the full schedule (it is also used to decide
    whether the next month has a meeting). ``quotes`` maps (year, month) to a
    futures quote. ``spot`` is the latest published EFFR.
    """
    realized = realized or {}
    schedule = sorted(meetings, key=lambda m: m.decision_date)
    meeting_months = {m.month for m in schedule}
    upcoming = [m for m in schedule if m.decision_date >= as_of]

    out: list[MeetingImplied] = []
    r_pre: float | None = spot.effr
    for mtg in upcoming:
        y, mo = mtg.month
        n = days_in_month(y, mo)
        d = mtg.decision_date.day
        res = MeetingImplied(mtg, None, r_pre, None, None, None, None, None)
        out.append(res)

        if r_pre is None:
            res.flags.append("chain_broken")
            res.steps.append("Not computed: an earlier meeting could not be priced.")
            continue

        if len(out) == 1:
            res.steps.append(
                f"r_pre = latest EFFR {spot.effr:.4f}% ({spot.date}, {spot.source})"
            )
        else:
            res.steps.append(f"r_pre = previous meeting's r_post = {r_pre:.4f}%")

        # Same-month estimate (if possible).
        same_r_post = None
        same_q = quotes.get((y, mo))
        amp = amplification(d, n) if d < n else math.inf
        same_steps: list[str] = []
        missing_fixings = None
        if same_q is not None and d < n:
            avg = implied_average_rate(same_q.price)
            try:
                pre_sum, n_real = _pre_meeting_sum(y, mo, d, r_pre, as_of, realized)
            except MissingData as e:
                missing_fixings = str(e)
                same_q = None
        if same_q is not None and d < n:
            same_r_post = solve_r_post(avg, pre_sum, d, n)
            same_steps = [
                f"{same_q.contract} price {same_q.price:.4f} -> month average {avg:.4f}%",
                f"N = {n}, d = {d} (decision {mtg.decision_date}, effective {mtg.effective_date})",
                (
                    f"pre-meeting sum = {pre_sum:.4f} ({n_real} realized days, "
                    f"{d - n_real} days at r_pre)"
                    if n_real
                    else f"pre-meeting sum = d * r_pre = {d} * {r_pre:.4f} = {pre_sum:.4f}"
                ),
                f"r_post = ({n} * {avg:.4f} - {pre_sum:.4f}) / ({n} - {d}) = {same_r_post:.4f}%",
                f"amplification N/(N-d) = {amp:.2f}",
            ]

        late = amp > late_threshold
        nxt = next_month(y, mo)
        nxt_q = quotes.get(nxt)
        use_next = late and nxt not in meeting_months and nxt_q is not None

        if use_next:
            r_post = implied_average_rate(nxt_q.price)
            res.method = "next_month"
            res.contract = nxt_q.contract
            res.quote_as_of = nxt_q.as_of
            res.amplification = 1.0
            res.steps.append(
                f"Late-month meeting (N/(N-d) = {amp:.2f} > {late_threshold}) and "
                f"{nxt_q.contract} month has no meeting: r_post = 100 - {nxt_q.price:.4f} = {r_post:.4f}%"
            )
            if same_r_post is not None:
                res.alternative_move_bp = (same_r_post - r_pre) * 100
                res.steps.append("Cross-check, same-month method:")
                res.steps.extend("  " + s for s in same_steps)
            elif missing_fixings:
                res.steps.append(f"Same-month cross-check unavailable: {missing_fixings}")
        elif same_r_post is not None:
            r_post = same_r_post
            res.method = "same_month"
            res.contract = same_q.contract
            res.quote_as_of = same_q.as_of
            res.amplification = amp
            res.steps.extend(same_steps)
            if late:
                res.flags.append("late_month_amplified")
                why = (
                    "next month also has a meeting"
                    if nxt in meeting_months
                    else "next month's contract is missing"
                )
                res.steps.append(f"Late-month meeting but {why}: same-month method, noise x{amp:.2f}")
        elif missing_fixings:
            res.flags.append("missing_effr_fixings")
            res.steps.append(f"Not computed: {missing_fixings}.")
            r_pre = None
            continue
        else:
            if d >= n:
                need = f"{nxt[0]}-{nxt[1]:02d} (decision on the last day of the month)"
            else:
                need = f"{y}-{mo:02d}"
            res.flags.append("missing_contract")
            res.steps.append(f"Not computed: no usable futures quote for {need}.")
            r_pre = None
            continue

        res.r_post = r_post
        res.move_bp = (r_post - r_pre) * 100
        res.steps.append(f"expected move = ({r_post:.4f} - {r_pre:.4f}) * 100 = {res.move_bp:+.2f} bp")
        r_pre = r_post

    return out
