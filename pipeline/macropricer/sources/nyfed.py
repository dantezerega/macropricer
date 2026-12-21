"""EFFR and target range from the New York Fed Markets API (no key needed).

https://markets.newyorkfed.org/api/rates/unsecured/effr/last/{n}.json
"""

from __future__ import annotations

from datetime import date

from ..models import RateObservation
from . import SourceError
from .http import get_json

URL = "https://markets.newyorkfed.org/api/rates/unsecured/effr/last/{n}.json"


def parse_effr(data: dict) -> list[RateObservation]:
    rows = data.get("refRates")
    if not rows:
        raise SourceError("NY Fed response has no refRates")
    out = []
    for r in rows:
        if r.get("type") != "EFFR":
            continue
        out.append(
            RateObservation(
                date=date.fromisoformat(r["effectiveDate"]),
                effr=float(r["percentRate"]),
                target_low=float(r["targetRateFrom"]),
                target_high=float(r["targetRateTo"]),
                source="NY Fed",
            )
        )
    if not out:
        raise SourceError("NY Fed response has no EFFR rows")
    return sorted(out, key=lambda o: o.date)


def fetch_effr(last_n: int = 40) -> list[RateObservation]:
    return parse_effr(get_json(URL.format(n=last_n)))
