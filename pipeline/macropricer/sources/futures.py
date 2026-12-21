"""Fed funds futures source adapters.

There is no free source whose terms allow automated collection and public
republication of CME ZQ prices (see docs/data-sources.md). Until a licensed
source is chosen, the only adapter is a hand-maintained JSON file. The file
lives in data/futures_manual/, is git-ignored, and is not published unless
PUBLISH_FUTURES=true.

File format:
{
  "source": "where the numbers were read, e.g. 'CME settlement page, read by hand'",
  "kind": "settlement" | "delayed_last" | "manual",
  "quotes": [{"contract": "ZQF27", "price": 95.8000, "as_of": "2027-01-04T21:00:00Z"}]
}
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from ..models import FuturesQuote, parse_zq_contract
from ..timeutil import parse_utc
from . import SourceError


class FuturesSource(Protocol):
    def quotes(self) -> dict[tuple[int, int], FuturesQuote]: ...


def parse_manual(data: dict) -> dict[tuple[int, int], FuturesQuote]:
    try:
        source = data["source"]
        kind = data["kind"]
        rows = data["quotes"]
    except KeyError as e:
        raise SourceError(f"futures file missing field {e}") from e
    if kind not in ("settlement", "delayed_last", "manual"):
        raise SourceError(f"unknown kind {kind!r}")
    out: dict[tuple[int, int], FuturesQuote] = {}
    for r in rows:
        y, m = parse_zq_contract(r["contract"])
        price = float(r["price"])
        if not 80.0 < price <= 100.5:
            raise SourceError(f"{r['contract']}: implausible price {price}")
        if (y, m) in out:
            raise SourceError(f"{r['contract']} listed twice")
        out[(y, m)] = FuturesQuote(y, m, price, parse_utc(r["as_of"]), source, kind)
    return out


class ManualFileSource:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def quotes(self) -> dict[tuple[int, int], FuturesQuote]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise SourceError(f"cannot read {self.path}: {e}") from e
        return parse_manual(data)
