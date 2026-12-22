"""Capture one raw snapshot of every source.

A snapshot stores what the sources returned (quotes, timestamps, errors), not
derived numbers: the site export recomputes everything from raw data with
the current, tested code, and records which code version did so. A failed
source is recorded as ok=false with its error; the export then falls back to
the last good snapshot for that source and labels it stale.

Futures are captured only when PUBLISH_FUTURES=true and a futures source is
configured, because the snapshots are committed to a public repository.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Callable

from . import storage
from .models import FuturesQuote, KalshiEventQuote, Meeting, RateObservation
from .sources import SourceError
from .timeutil import UTC, decision_datetime, parse_utc, to_iso

SCHEMA = 1
SNAPSHOT_MEETINGS = 4  # Kalshi events captured per snapshot (nearest first)


def workflow_run() -> dict | None:
    """The GitHub Actions run that took this snapshot, if any."""
    run_id = os.environ.get("GITHUB_RUN_ID")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not (run_id and repo):
        return None
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    return {"id": run_id, "url": f"{server}/{repo}/actions/runs/{run_id}"}


def code_version() -> str:
    sha = os.environ.get("GITHUB_SHA")
    if sha:
        return sha[:12]
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"], capture_output=True, text=True,
            cwd=storage.REPO_ROOT, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def publish_futures() -> bool:
    return os.environ.get("PUBLISH_FUTURES", "false").strip().lower() == "true"


# --- serialisation ------------------------------------------------------------

def event_to_raw(e: KalshiEventQuote) -> dict:
    return {
        "event_ticker": e.event_ticker,
        "meeting_date": e.meeting_date.isoformat(),
        "close_time": to_iso(e.close_time),
        "mutually_exclusive": e.mutually_exclusive,
        "notes": list(e.notes),
        "outcomes": [
            {
                "ticker": o.ticker, "label": o.label,
                "bid": o.yes_bid, "ask": o.yes_ask,
                "bid_size": o.yes_bid_size, "ask_size": o.yes_ask_size,
                "last": o.last_price, "volume": o.volume, "open_interest": o.open_interest,
            }
            for o in e.outcomes
        ],
    }


def rate_to_raw(o: RateObservation) -> dict:
    return {"date": o.date.isoformat(), "effr": o.effr, "target_low": o.target_low,
            "target_high": o.target_high, "source": o.source}


def rate_from_raw(r: dict) -> RateObservation:
    return RateObservation(date.fromisoformat(r["date"]), r["effr"], r["target_low"], r["target_high"], r["source"])


def futures_to_raw(q: FuturesQuote) -> dict:
    return {"contract": q.contract, "price": q.price, "as_of": to_iso(q.as_of), "source": q.source, "kind": q.kind}


def meeting_to_raw(m: Meeting) -> dict:
    return {"start_date": m.start_date.isoformat(), "decision_date": m.decision_date.isoformat(), "has_sep": m.has_sep}


def meeting_from_raw(r: dict) -> Meeting:
    return Meeting(date.fromisoformat(r["start_date"]), date.fromisoformat(r["decision_date"]), r["has_sep"])


# --- capture ------------------------------------------------------------------

@dataclass
class Fetchers:
    kalshi: Callable[[], list[KalshiEventQuote]]
    effr: Callable[[], list[RateObservation]]
    meetings: Callable[[], list[Meeting]]
    futures: Callable[[], dict] | None = None  # returns {(y, m): FuturesQuote}


def _try(fn):
    try:
        return fn(), None
    except (SourceError, ValueError, KeyError, OSError) as e:
        return None, f"{type(e).__name__}: {e}"


def capture(
    fetch: Fetchers,
    now: datetime,
    views_dir: Path,
    include_futures: bool,
) -> tuple[dict, dict]:
    """Return (snapshot record, side data for the other stores)."""
    events, k_err = _try(fetch.kalshi)
    rates, r_err = _try(fetch.effr)
    meetings, m_err = _try(fetch.meetings)

    rec: dict = {"schema": SCHEMA, "captured_at": to_iso(now), "code_version": code_version()}
    run = workflow_run()
    if run:
        rec["run"] = run

    if events is not None:
        upcoming = [e for e in events if decision_datetime(e.meeting_date) > now or e.close_time > now]
        upcoming = sorted(upcoming, key=lambda e: e.meeting_date)[:SNAPSHOT_MEETINGS]
        rec["kalshi"] = {"ok": True, "as_of": to_iso(events[0].as_of) if events else to_iso(now),
                         "events": [event_to_raw(e) for e in upcoming]}
    else:
        rec["kalshi"] = {"ok": False, "error": k_err}

    if rates is not None:
        rec["effr"] = {"ok": True, "latest": rate_to_raw(rates[-1])}
    else:
        rec["effr"] = {"ok": False, "error": r_err}

    rec["fomc_calendar"] = {"ok": meetings is not None, **({"error": m_err} if m_err else {})}

    if include_futures and fetch.futures is not None:
        quotes, f_err = _try(fetch.futures)
        if quotes is not None:
            rec["futures"] = {"ok": True, "published": True,
                              "quotes": [futures_to_raw(q) for _, q in sorted(quotes.items())]}
        else:
            rec["futures"] = {"ok": False, "published": True, "error": f_err}
    else:
        rec["futures"] = {"ok": False, "published": False,
                          "error": "futures not published pending CME data licensing"}

    rec["views"] = {
        p.name: storage.sha256_file(p)
        for p in sorted(views_dir.glob("*.md"))
        if p.name.lower() not in ("readme.md", "template.md")
    }

    side = {"events": events or [], "rates": rates or [], "meetings": meetings}
    return rec, side


def store(rec: dict, side: dict, root: Path = storage.DATA) -> dict:
    """Append the snapshot and update the side stores. Returns counts."""
    counts = {"snapshot": storage.append_jsonl(storage.snapshot_path(parse_utc(rec["captured_at"]), root), [rec])}

    # EFFR: append only dates not seen before.
    effr_path = root / "effr.jsonl"
    seen = {r["date"] for r in storage.read_jsonl(effr_path)}
    new = [rate_to_raw(o) for o in side["rates"] if o.date.isoformat() not in seen]
    counts["effr"] = storage.append_jsonl(effr_path, new)

    # Rules text: append when its hash changes.
    counts["rules"] = 0
    for e in side["events"]:
        path = root / "rules" / f"{e.event_ticker}.jsonl"
        text = "\n\n".join(f"{o.ticker}\n{o.rules_primary}\n{o.rules_secondary}" for o in e.outcomes)
        h = storage.sha256_text(text)
        prior = storage.read_jsonl(path)
        if not prior or prior[-1]["sha256"] != h:
            storage.append_jsonl(path, [{"captured_at": rec["captured_at"], "sha256": h, "rules": [
                {"ticker": o.ticker, "label": o.label, "primary": o.rules_primary, "secondary": o.rules_secondary}
                for o in e.outcomes]}])
            counts["rules"] += 1

    if side["meetings"]:
        storage.write_json(root / "reference" / "fomc_meetings.json",
                           {"source": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
                            "meetings": [meeting_to_raw(m) for m in side["meetings"]]})
    return counts


def in_decision_window(meetings: list[Meeting], now: datetime, before_minutes: int = 125) -> bool:
    """True from ~2 hours before a 2 p.m. ET decision until the decision."""
    for m in meetings:
        dt = decision_datetime(m.decision_date)
        if 0 <= (dt - now).total_seconds() <= before_minutes * 60:
            return True
    return False


def now_utc() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)
