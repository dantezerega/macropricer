"""Snapshot storage, stale handling, outcomes and site export. SYNTHETIC DATA ONLY,
written to a temporary directory."""

from datetime import date, datetime, timedelta, timezone

import pytest

from macropricer import export, storage
from macropricer.models import Meeting, RateObservation
from macropricer.outcomes import detect_outcome, kalshi_result_move, outcome_record
from macropricer.snapshot import Fetchers, capture, in_decision_window, store
from macropricer.sources import SourceError

from .conftest import SYNTHETIC, event, five_bucket, fq

UTC = timezone.utc
T = datetime(2027, 1, 4, 15, 0, tzinfo=UTC)
JAN = Meeting(date(2027, 1, 26), date(2027, 1, 27))
MAR = Meeting(date(2027, 3, 16), date(2027, 3, 17))


def rates(*rows):
    return [RateObservation(date.fromisoformat(d), e, lo, hi, SYNTHETIC) for d, e, lo, hi in rows]


RATES = rates(("2026-12-31", 4.14, 4.00, 4.25), ("2027-01-01", 4.14, 4.00, 4.25))


def ok_fetchers(as_of=T, futures=None):
    return Fetchers(
        kalshi=lambda: [event(five_bucket(), as_of=as_of)],
        effr=lambda: RATES,
        meetings=lambda: [JAN, MAR],
        futures=futures,
    )


def failing():
    raise SourceError("HTTP 503 (synthetic failure)")


@pytest.fixture
def root(tmp_path):
    (tmp_path / "views").mkdir()
    return tmp_path


def run(root, now, fetch, include_futures=False):
    rec, side = capture(fetch, now, root / "views", include_futures)
    store(rec, side, root / "data")
    return rec


def test_snapshot_append_only(root):
    run(root, T, ok_fetchers())
    path = storage.snapshot_path(T, root / "data")
    first = path.read_text(encoding="utf-8")
    run(root, T + timedelta(minutes=30), ok_fetchers(as_of=T + timedelta(minutes=30)))
    second = path.read_text(encoding="utf-8")
    assert second.startswith(first)  # earlier line untouched
    assert len(storage.read_jsonl(path)) == 2


def test_effr_and_rules_dedup(root):
    run(root, T, ok_fetchers())
    run(root, T + timedelta(minutes=30), ok_fetchers())
    assert len(storage.read_jsonl(root / "data" / "effr.jsonl")) == 2
    assert len(storage.read_jsonl(root / "data" / "rules" / "SYN-27JAN.jsonl")) == 1


def test_futures_not_stored_unless_published(root):
    fut = lambda: {(2027, 2): fq(2027, 2, 95.70)}
    rec = run(root, T, ok_fetchers(futures=fut), include_futures=False)
    assert rec["futures"] == {"ok": False, "published": False,
                              "error": "futures not published pending CME data licensing"}
    rec = run(root, T, ok_fetchers(futures=fut), include_futures=True)
    assert rec["futures"]["published"] and rec["futures"]["quotes"][0]["contract"] == "ZQG27"


def test_failed_source_recorded_and_last_good_marked_stale(root):
    run(root, T, ok_fetchers())
    later = T + timedelta(hours=2)
    bad = Fetchers(kalshi=failing, effr=lambda: RATES, meetings=lambda: [JAN, MAR])
    rec = run(root, later, bad)
    assert rec["kalshi"] == {"ok": False, "error": "SourceError: HTTP 503 (synthetic failure)"}
    site = export.build(root / "data", now=later, views_dir=root / "views")
    k = site["sources"]["kalshi"]
    assert k["as_of"] == "2027-01-04T15:00:00Z"  # last good value kept, with its timestamp
    assert k["stale"] is True and k["last_attempt_ok"] is False
    # The last good numbers are still shown.
    assert site["upcoming"][0]["latest"]["kalshi"]["expected_move_bp"] == pytest.approx(14.25 / 1.04, abs=1e-4)


def test_fresh_source_not_stale(root):
    run(root, T, ok_fetchers())
    site = export.build(root / "data", now=T + timedelta(minutes=10), views_dir=root / "views")
    assert site["sources"]["kalshi"]["stale"] is False


def test_view_hash_recorded_and_first_capture(root):
    (root / "views" / "2027-01-fomc.md").write_text("paper trade view (synthetic)", encoding="utf-8")
    (root / "views" / "TEMPLATE.md").write_text("template", encoding="utf-8")
    rec = run(root, T, ok_fetchers())
    assert list(rec["views"]) == ["2027-01-fomc.md"]
    export.build(root / "data", now=T, views_dir=root / "views")
    import json
    doc = json.loads((root / "data" / "site" / "meetings" / "2027-01-27.json").read_text(encoding="utf-8"))
    assert doc["view"]["exists"] and doc["view"]["first_captured_before_decision"]
    assert doc["view"]["capture_history"][0]["first_captured_at"] == "2027-01-04T15:00:00Z"


def test_final_pre_decision_and_track_record(root):
    # Captures at 18:50Z (pre) and 19:10Z (post, EST decision at 19:00Z).
    pre = datetime(2027, 1, 27, 18, 50, tzinfo=UTC)
    post = datetime(2027, 1, 27, 19, 10, tzinfo=UTC)
    run(root, pre, ok_fetchers(as_of=pre))
    # After the decision the event is no longer upcoming; capture still runs.
    run(root, post, Fetchers(kalshi=lambda: [], effr=lambda: RATES, meetings=lambda: [JAN, MAR]))
    storage.append_jsonl(root / "data" / "outcomes.jsonl", [{"decision_date": "2027-01-27", "move_bp": 25}])
    export.build(root / "data", now=post + timedelta(days=2), views_dir=root / "views")
    import json
    tr = json.loads((root / "data" / "site" / "track_record.json").read_text(encoding="utf-8"))
    assert tr["sample_size"] == 1
    m = tr["meetings"][0]
    assert m["final_snapshot_at"] == "2027-01-27T18:50:00Z"
    assert m["actual_move_bp"] == 25
    assert m["kalshi_error_bp"] == pytest.approx(14.25 / 1.04 - 25, abs=1e-3)
    assert m["futures_move_bp"] is None  # futures not published


def test_detect_outcome():
    rs = rates(("2027-01-26", 4.14, 4.00, 4.25), ("2027-01-27", 4.14, 4.00, 4.25), ("2027-01-28", 4.39, 4.25, 4.50))
    o = detect_outcome(JAN, rs)
    assert o.move_bp == 25 and o.after_date == "2027-01-28"


def test_detect_outcome_waits_for_data():
    assert detect_outcome(JAN, rates(("2027-01-27", 4.14, 4.00, 4.25))) is None


def test_outcome_record_flags_disagreement():
    rs = rates(("2027-01-27", 4.14, 4.00, 4.25), ("2027-01-28", 4.14, 4.00, 4.25))
    rec = outcome_record(detect_outcome(JAN, rs), 25, "2027-01-28T12:00:00Z")
    assert rec["move_bp"] == 0 and "kalshi_settlement_disagrees" in rec["flags"]


def test_kalshi_result_move():
    ev = {"markets": [
        {"ticker": "S-H0", "yes_sub_title": "Fed maintains rate", "result": "no"},
        {"ticker": "S-H25", "yes_sub_title": "Hike 25bps", "result": "yes"},
    ]}
    assert kalshi_result_move(ev) == 25
    assert kalshi_result_move({"markets": []}) is None


def test_decision_window_dst():
    # EDT: Mar 17 2027 decision at 18:00Z. 16:00Z is inside, 15:50Z outside.
    assert in_decision_window([MAR], datetime(2027, 3, 17, 16, 0, tzinfo=UTC))
    assert not in_decision_window([MAR], datetime(2027, 3, 17, 15, 50, tzinfo=UTC))
    assert not in_decision_window([MAR], datetime(2027, 3, 17, 18, 1, tzinfo=UTC))
    # EST: Jan 27 decision at 19:00Z, so 18:30Z is inside.
    assert in_decision_window([JAN], datetime(2027, 1, 27, 18, 30, tzinfo=UTC))


def test_snapshot_links_its_workflow_run(root, monkeypatch):
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/repo")
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    (root / "views" / "2027-01-fomc.md").write_text("paper trade view (synthetic)", encoding="utf-8")
    rec = run(root, T, ok_fetchers())
    assert rec["run"] == {"id": "123", "url": "https://github.com/example/repo/actions/runs/123"}
    export.build(root / "data", now=T, views_dir=root / "views")
    import json
    doc = json.loads((root / "data" / "site" / "meetings" / "2027-01-27.json").read_text(encoding="utf-8"))
    assert doc["view"]["capture_history"][0]["run_url"].endswith("/actions/runs/123")


def test_no_run_link_outside_actions(root, monkeypatch):
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    assert "run" not in run(root, T, ok_fetchers())


def test_rebuilt_snapshots_never_enter_track_record(root):
    pre = datetime(2027, 1, 27, 18, 50, tzinfo=UTC)
    live = datetime(2027, 1, 27, 17, 0, tzinfo=UTC)
    run(root, live, ok_fetchers(as_of=live))
    # A later snapshot marked as rebuilt (synthetic) must not be chosen as final.
    rec, side = capture(ok_fetchers(as_of=pre), pre, root / "views", False)
    rec["rebuilt"] = True
    store(rec, side, root / "data")
    site = export.build(root / "data", now=pre + timedelta(days=1), views_dir=root / "views")
    import json
    tr = json.loads((root / "data" / "site" / "track_record.json").read_text(encoding="utf-8"))
    assert tr["meetings"][0]["final_snapshot_at"] == "2027-01-27T17:00:00Z"
    doc = json.loads((root / "data" / "site" / "meetings" / "2027-01-27.json").read_text(encoding="utf-8"))
    assert [h["rebuilt"] for h in doc["history"]] == [False, True]
    assert [m["decision_date"] for m in site["meeting_index"]] == ["2027-01-27", "2027-03-17"][: len(site["meeting_index"])]
    assert site["meeting_index"][0]["decided"] is True
