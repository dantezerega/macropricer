"""Scheduled FOMC meetings from federalreserve.gov.

https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm

Each year's panel lists meetings as a month label ("January", "Apr/May") and
a day range ("26-27", "30-1", "16-17*" where * marks a Summary of Economic
Projections). Entries with a parenthetical such as "22 (notation vote)" or
"(unscheduled)" are not scheduled meetings and are skipped.
"""

from __future__ import annotations

import re
from datetime import date

from ..models import Meeting
from .http import get

URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"

MONTHS = {
    name.lower(): i
    for i, name in enumerate(
        ["January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December"],
        start=1,
    )
}
ABBR = {k[:3]: v for k, v in MONTHS.items()}

_PANEL = re.compile(r"(\d{4}) FOMC Meetings")
_ENTRY = re.compile(
    r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<',
    re.S,
)


def _month(label: str) -> int:
    key = label.strip().lower()
    if key in MONTHS:
        return MONTHS[key]
    if key[:3] in ABBR:
        return ABBR[key[:3]]
    raise ValueError(f"unknown month label {label!r}")


def parse_entry(year: int, month_label: str, day_text: str) -> Meeting | None:
    text = day_text.strip()
    if "(" in text:
        return None  # notation vote, unscheduled, etc.
    sep = text.endswith("*")
    text = text.rstrip("*").strip()
    parts = [p.strip() for p in month_label.split("/")]
    m = re.fullmatch(r"(\d{1,2})-(\d{1,2})", text)
    if not m:
        raise ValueError(f"unrecognised FOMC date {day_text!r} ({month_label} {year})")
    d1, d2 = int(m.group(1)), int(m.group(2))
    m1 = _month(parts[0])
    m2 = _month(parts[-1])
    if len(parts) == 1 and d2 < d1:
        raise ValueError(f"day range {text!r} crosses a month but label is {month_label!r}")
    y2 = year + 1 if m2 < m1 else year
    return Meeting(start_date=date(year, m1, d1), decision_date=date(y2, m2, d2), has_sep=sep)


def parse_calendar(html: str) -> list[Meeting]:
    panels = _PANEL.split(html)
    # split -> [prefix, year1, body1, year2, body2, ...]
    meetings: list[Meeting] = []
    for i in range(1, len(panels) - 1, 2):
        year = int(panels[i])
        for month_label, day_text in _ENTRY.findall(panels[i + 1]):
            mtg = parse_entry(year, month_label, day_text)
            if mtg:
                meetings.append(mtg)
    return sorted(set(meetings), key=lambda m: m.decision_date)


def fetch_meetings() -> list[Meeting]:
    return parse_calendar(get(URL).text)
