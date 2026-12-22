"""Build the JSON files the website reads, from raw snapshots.

Everything derived is recomputed here from raw data with the current code.
Output (overwritten each run; inputs stay append-only):

  data/site/latest.json           home page: sources status, next meeting, upcoming meetings
  data/site/meetings/<date>.json  meeting detail: outcome table, gap history, outcome, view
  data/site/track_record.json     every decided meeting
"""

from __future__ import annotations

import subprocess
from datetime import date, datetime
from pathlib import Path

from . import config, storage
from .compare import compare
from .futures_math import implied_path, two_outcome_probabilities
from .kalshi_math import implied_distribution, parse_outcome_move
from .models import FuturesQuote, KalshiEventQuote, OutcomeQuote, parse_zq_contract
from .snapshot import code_version, meeting_from_raw, rate_from_raw
from .timeutil import age_seconds, decision_datetime, et_date, last_before, parse_utc, pre_decision_cutoff, to_iso


def _r(x, nd=4):
    return None if x is None else round(x, nd)


def event_from_raw(e: dict, as_of: datetime) -> KalshiEventQuote:
    outs = []
    for o in e["outcomes"]:
        move, open_ended = parse_outcome_move(o["ticker"], o["label"])
        outs.append(OutcomeQuote(
            ticker=o["ticker"], label=o["label"], move_bp=move, open_ended=open_ended,
            yes_bid=o["bid"], yes_ask=o["ask"], yes_bid_size=o["bid_size"], yes_ask_size=o["ask_size"],
            last_price=o["last"], volume=o["volume"], open_interest=o["open_interest"],
            rules_primary="", rules_secondary="",
        ))
    return KalshiEventQuote(
        event_ticker=e["event_ticker"], meeting_date=date.fromisoformat(e["meeting_date"]),
        close_time=parse_utc(e["close_time"]), as_of=as_of, outcomes=tuple(outs),
        mutually_exclusive=e["mutually_exclusive"], notes=tuple(e.get("notes", [])),
    )


def futures_from_raw(f: dict) -> dict:
    if not f.get("ok") or not f.get("published"):
        return {}
    out = {}
    for q in f["quotes"]:
        y, m = parse_zq_contract(q["contract"])
        out[(y, m)] = FuturesQuote(y, m, q["price"], parse_utc(q["as_of"]), q["source"], q["kind"])
    return out


class Context:
    """Loaded inputs shared by all summaries."""

    def __init__(self, root: Path):
        self.root = root
        self.snapshots = list(storage.iter_snapshots(root))
        ref = root / "reference" / "fomc_meetings.json"
        import json
        self.meetings = (
            [meeting_from_raw(m) for m in json.loads(ref.read_text(encoding="utf-8"))["meetings"]]
            if ref.exists() else []
        )
        self.rates = sorted((rate_from_raw(r) for r in storage.read_jsonl(root / "effr.jsonl")), key=lambda r: r.date)
        self.outcomes = {o["decision_date"]: o for o in storage.read_jsonl(root / "outcomes.jsonl")}


def summarize(ctx: Context, snap: dict, ev_raw: dict) -> dict:
    """Kalshi (and, if published, futures and comparison) for one event in one snapshot."""
    as_of = parse_utc(snap["kalshi"]["as_of"])
    ev = event_from_raw(ev_raw, as_of)
    k = implied_distribution(ev)
    out: dict = {
        "captured_at": snap["captured_at"],
        # Set on snapshots rebuilt after the fact (e.g. from candlesticks);
        # live collection never sets it.
        "rebuilt": bool(snap.get("rebuilt")),
        "kalshi": {
            "as_of": to_iso(as_of),
            "complete": k.complete,
            "expected_move_bp": _r(k.expected_move_bp),
            "raw_sum": _r(k.raw_sum),
            "issues": k.issues,
            "assumptions": k.assumptions,
            "outcomes": [
                {
                    "ticker": o.quote.ticker, "label": o.quote.label, "move_bp": o.quote.move_bp,
                    "open_ended": o.quote.open_ended, "bid": o.quote.yes_bid, "ask": o.quote.yes_ask,
                    "bid_size": o.quote.yes_bid_size, "ask_size": o.quote.yes_ask_size,
                    "last": o.quote.last_price, "volume": o.quote.volume, "open_interest": o.quote.open_interest,
                    "mid": _r(o.mid), "half_spread": _r(o.half_spread), "flags": o.flags,
                    "probability": _r(k.probabilities.get(o.quote.ticker)),
                }
                for o in k.outcomes
            ],
        },
        "futures": None,
        "comparison": None,
    }

    quotes = futures_from_raw(snap.get("futures", {}))
    if quotes and ctx.meetings:
        d0 = et_date(as_of)
        known = [r for r in ctx.rates if r.date < d0]
        if known:
            path = implied_path(ctx.meetings, quotes, known[-1], d0, {r.date: r.effr for r in known})
            fut = next((r for r in path if r.meeting.decision_date == ev.meeting_date), None)
            if fut is not None:
                out["futures"] = {
                    "method": fut.method, "contract": fut.contract,
                    "as_of": to_iso(fut.quote_as_of) if fut.quote_as_of else None,
                    "r_pre": _r(fut.r_pre), "r_post": _r(fut.r_post), "move_bp": _r(fut.move_bp),
                    "amplification": _r(fut.amplification), "alternative_move_bp": _r(fut.alternative_move_bp),
                    "flags": fut.flags, "steps": fut.steps,
                    "two_outcome": (
                        {str(k_): _r(v) for k_, v in two_outcome_probabilities(fut.move_bp).items()}
                        if fut.move_bp is not None else None
                    ),
                }
                c = compare(k, as_of, fut)
                b = c.band
                out["comparison"] = {
                    "status": c.status, "gap_bp": _r(c.gap_bp), "label": c.label,
                    "seconds_apart": _r(c.seconds_apart, 0), "reasons": c.reasons,
                    "band": None if b is None else {
                        "kalshi_spread_bp": _r(b.kalshi_spread_bp), "kalshi_fee_bp": _r(b.kalshi_fee_bp),
                        "futures_tick_bp": _r(b.futures_tick_bp), "total_bp": _r(b.total_bp), "notes": b.notes,
                        "rows": [
                            {"ticker": r.ticker, "move_bp": r.move_bp, "mid": _r(r.mid),
                             "half_spread": _r(r.half_spread), "fee": _r(r.fee, 6),
                             "sensitivity_bp": _r(r.sensitivity_bp), "spread_bp": _r(r.spread_bp),
                             "fee_bp": _r(r.fee_bp)}
                            for r in b.rows
                        ],
                    },
                }
    return out


def _history_point(s: dict) -> dict:
    c = s["comparison"] or {}
    return {
        "t": s["captured_at"],
        "kalshi_move_bp": s["kalshi"]["expected_move_bp"],
        "futures_move_bp": (s["futures"] or {}).get("move_bp"),
        "gap_bp": c.get("gap_bp"),
        "band_bp": (c.get("band") or {}).get("total_bp"),
        "label": c.get("label"),
        "status": c.get("status"),
        "rebuilt": bool(s.get("rebuilt")),
    }


def _source_status(snaps: list[dict], key: str, now: datetime, stale_after: float, as_of_fn) -> dict:
    last = snaps[-1][key] if snaps else None
    good = next((s for s in reversed(snaps) if s.get(key, {}).get("ok")), None)
    st: dict = {"last_attempt": snaps[-1]["captured_at"] if snaps else None,
                "last_attempt_ok": bool(last and last.get("ok")),
                "last_error": None if not last or last.get("ok") else last.get("error"),
                "as_of": None, "stale": True}
    if good:
        as_of = as_of_fn(good)
        st["as_of"] = to_iso(as_of)
        st["stale"] = age_seconds(as_of, now) > stale_after
    return st


def _git_commits(path: Path) -> list[dict]:
    """Commits that touched a file, oldest first. Needs full git history
    (the workflow checks out with fetch-depth 0); empty if git is unavailable."""
    try:
        out = subprocess.run(
            ["git", "log", "--format=%H %cI", "--follow", "--", str(path)],
            capture_output=True, text=True, cwd=storage.REPO_ROOT, check=True, timeout=30,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    rows = [line.split(" ", 1) for line in out.splitlines() if " " in line]
    return [{"sha": sha, "committed_at": when} for sha, when in reversed(rows)]


def _view_info(ctx: Context, decision: date, repo_views: Path) -> dict:
    name = f"{decision:%Y-%m}-fomc.md"
    path = repo_views / name
    history = []
    for s in ctx.snapshots:
        h = s.get("views", {}).get(name)
        if h and (not history or history[-1]["sha256"] != h):
            history.append({"first_captured_at": s["captured_at"], "sha256": h,
                            "run_url": (s.get("run") or {}).get("url"),
                            "code_version": s.get("code_version")})
    return {
        "file": f"views/{name}",
        "exists": path.exists(),
        "markdown": path.read_text(encoding="utf-8") if path.exists() else None,
        "capture_history": history,
        "commits": _git_commits(path) if path.exists() else [],
        "first_captured_before_decision": bool(history)
        and parse_utc(history[0]["first_captured_at"]) < decision_datetime(decision),
    }


def build(root: Path = storage.DATA, now: datetime | None = None, views_dir: Path | None = None) -> dict:
    from .snapshot import now_utc

    now = now or now_utc()
    views_dir = views_dir or storage.REPO_ROOT / "views"
    ctx = Context(root)
    snaps = ctx.snapshots
    site = root / "site"

    # Per-meeting summaries across all snapshots.
    per_meeting: dict[str, list[dict]] = {}
    tickers: dict[str, str] = {}
    close_times: dict[str, str] = {}
    for s in snaps:
        if not s.get("kalshi", {}).get("ok"):
            continue
        for ev in s["kalshi"]["events"]:
            md = ev["meeting_date"]
            tickers[md] = ev["event_ticker"]
            close_times[md] = ev["close_time"]
            per_meeting.setdefault(md, []).append(summarize(ctx, s, ev))

    status = {
        "kalshi": _source_status(snaps, "kalshi", now, config.STALE_AFTER_SECONDS["kalshi"],
                                 lambda s: parse_utc(s["kalshi"]["as_of"])),
        "effr": _source_status(snaps, "effr", now, config.STALE_AFTER_SECONDS["effr"],
                               lambda s: datetime.combine(date.fromisoformat(s["effr"]["latest"]["date"]),
                                                          datetime.min.time(), tzinfo=now.tzinfo)),
        "futures": {"published": bool(snaps and snaps[-1].get("futures", {}).get("published")),
                    "note": (snaps[-1].get("futures", {}).get("error") if snaps else None)},
    }
    last_effr = next((s["effr"]["latest"] for s in reversed(snaps) if s.get("effr", {}).get("ok")), None)

    meeting_files = []
    upcoming, decided = [], []
    for md in sorted(per_meeting):
        hist = per_meeting[md]
        d = date.fromisoformat(md)
        cutoff = pre_decision_cutoff(d, parse_utc(close_times[md]))
        # The track record uses only snapshots captured live, never rebuilt ones.
        live = [h for h in hist if not h.get("rebuilt")]
        final_t = last_before([parse_utc(h["captured_at"]) for h in live], cutoff)
        final = next((h for h in live if parse_utc(h["captured_at"]) == final_t), None) if final_t else None
        is_decided = decision_datetime(d) <= now
        doc = {
            "decision_date": md,
            "decision_time": to_iso(decision_datetime(d)),
            "event_ticker": tickers[md],
            "kalshi_close_time": close_times[md],
            "decided": is_decided,
            "latest": hist[-1],
            "history": [_history_point(h) for h in hist],
            "final_pre_decision": final,
            "outcome": ctx.outcomes.get(md),
            "kalshi_series": tickers[md].split("-")[0],
            "view": _view_info(ctx, d, views_dir),
            "rules": (storage.read_jsonl(root / "rules" / f"{tickers[md]}.jsonl") or [None])[-1],
        }
        storage.write_json(site / "meetings" / f"{md}.json", doc)
        meeting_files.append(md)
        (decided if is_decided else upcoming).append(doc)

    track = []
    for doc in decided:
        f, o = doc["final_pre_decision"], doc["outcome"]
        k_move = f["kalshi"]["expected_move_bp"] if f else None
        f_move = (f["futures"] or {}).get("move_bp") if f else None
        actual = o["move_bp"] if o else None
        track.append({
            "decision_date": doc["decision_date"],
            "final_snapshot_at": f["captured_at"] if f else None,
            "kalshi_move_bp": k_move,
            "futures_move_bp": f_move,
            "actual_move_bp": actual,
            "kalshi_error_bp": _r(k_move - actual) if None not in (k_move, actual) else None,
            "futures_error_bp": _r(f_move - actual) if None not in (f_move, actual) else None,
            "view_file": doc["view"]["file"] if doc["view"]["exists"] else None,
            "view_first_captured_before_decision": doc["view"]["first_captured_before_decision"],
        })
    storage.write_json(site / "track_record.json", {
        "generated_at": to_iso(now),
        "sample_size": len(track),
        "note": "Sample is small; no conclusions are drawn from it.",
        "meetings": track,
    })

    latest = {
        "generated_at": to_iso(now),
        "code_version": code_version(),
        "collection_started": snaps[0]["captured_at"] if snaps else None,
        "snapshot_count": len(snaps),
        "sources": status,
        "effr": last_effr,
        "assumptions": {
            "open_bucket_extra_bp": config.OPEN_BUCKET_EXTRA_BP,
            "pairing_window_seconds": config.PAIRING_WINDOW_SECONDS,
            "wide_spread_dollars": config.WIDE_SPREAD_DOLLARS,
            "kalshi_taker_fee_coef": config.KALSHI_TAKER_FEE_COEF,
            "kalshi_fee_verified": config.KALSHI_FEE_VERIFIED,
            "zq_tick": config.ZQ_TICK,
            "zq_tick_verified": config.ZQ_TICK_VERIFIED,
            "late_month_amplification": config.LATE_MONTH_AMPLIFICATION,
            "stale_after_seconds": config.STALE_AFTER_SECONDS,
        },
        "next_meeting": (
            {"decision_date": upcoming[0]["decision_date"], "decision_time": upcoming[0]["decision_time"],
             "event_ticker": upcoming[0]["event_ticker"]} if upcoming else None
        ),
        "upcoming": [
            {"decision_date": d["decision_date"], "decision_time": d["decision_time"],
             "event_ticker": d["event_ticker"], "latest": d["latest"],
             "history": d["history"]}
            for d in upcoming
        ],
        "meeting_files": meeting_files,
        "meeting_index": [
            {"decision_date": d["decision_date"], "decided": d["decided"], "event_ticker": d["event_ticker"],
             "has_view": d["view"]["exists"]}
            for d in sorted(decided + upcoming, key=lambda d: d["decision_date"])
        ],
        "repo_url": "https://github.com/dantezerega/macropricer",
    }
    storage.write_json(site / "latest.json", latest)
    return latest
