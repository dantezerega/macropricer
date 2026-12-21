"""Time handling. All stored timestamps are timezone-aware UTC.

The FOMC statement is released at 2:00 p.m. America/New_York, which is 19:00
UTC under EST and 18:00 UTC under EDT. Never hardcode the UTC hour.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
UTC = timezone.utc
DECISION_TIME_ET = time(14, 0)


def parse_utc(value: str) -> datetime:
    """Parse an ISO-8601 timestamp (``Z`` or offset) into aware UTC."""
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {value!r}")
    return dt.astimezone(UTC)


def to_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        raise ValueError("naive datetime")
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def decision_datetime(decision_date: date) -> datetime:
    """2:00 p.m. ET on the decision date, as aware UTC."""
    return datetime.combine(decision_date, DECISION_TIME_ET, tzinfo=ET).astimezone(UTC)


def days_in_month(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def next_month(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def seconds_apart(a: datetime, b: datetime) -> float:
    return abs((a - b).total_seconds())


def age_seconds(as_of: datetime, now: datetime) -> float:
    return (now - as_of).total_seconds()


def is_stale(as_of: datetime, now: datetime, max_age_seconds: float) -> bool:
    return age_seconds(as_of, now) > max_age_seconds


def et_date(dt: datetime) -> date:
    """Calendar date in New York for an aware datetime."""
    return dt.astimezone(ET).date()


def pre_decision_cutoff(decision_date: date, market_close: datetime | None = None) -> datetime:
    """Latest moment a quote still counts as 'pre-decision': the earlier of
    2 p.m. ET on the decision day and the market's own close time."""
    cutoff = decision_datetime(decision_date)
    if market_close is not None and market_close < cutoff:
        return market_close
    return cutoff


def last_before(times: list[datetime], cutoff: datetime) -> datetime | None:
    """The latest timestamp strictly before cutoff, or None."""
    eligible = [t for t in times if t < cutoff]
    return max(eligible) if eligible else None


def daterange(start: date, end_inclusive: date):
    d = start
    while d <= end_inclusive:
        yield d
        d += timedelta(days=1)
