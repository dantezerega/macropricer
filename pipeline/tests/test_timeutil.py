"""Time zones and daylight saving around the 2 p.m. ET decision. SYNTHETIC DATA ONLY."""

from datetime import date, datetime, timedelta, timezone

import pytest

from macropricer.timeutil import (
    decision_datetime,
    is_stale,
    last_before,
    parse_utc,
    pre_decision_cutoff,
    to_iso,
)

UTC = timezone.utc


def test_decision_time_est():
    assert decision_datetime(date(2027, 1, 27)) == datetime(2027, 1, 27, 19, 0, tzinfo=UTC)


def test_decision_time_edt():
    # DST began Sunday 14 Mar 2027.
    assert decision_datetime(date(2027, 3, 17)) == datetime(2027, 3, 17, 18, 0, tzinfo=UTC)


def test_dst_boundary_days():
    assert decision_datetime(date(2027, 3, 12)) == datetime(2027, 3, 12, 19, 0, tzinfo=UTC)  # Fri before
    assert decision_datetime(date(2027, 3, 15)) == datetime(2027, 3, 15, 18, 0, tzinfo=UTC)  # Mon after
    # DST ended Sunday 7 Nov 2027.
    assert decision_datetime(date(2027, 11, 5)) == datetime(2027, 11, 5, 18, 0, tzinfo=UTC)
    assert decision_datetime(date(2027, 11, 8)) == datetime(2027, 11, 8, 19, 0, tzinfo=UTC)


def test_final_snapshot_edt_excludes_1802z():
    # Mar 17 2027 (EDT): decision 18:00Z. A 18:02Z capture is post-decision.
    times = [datetime(2027, 3, 17, 17, 58, tzinfo=UTC), datetime(2027, 3, 17, 18, 2, tzinfo=UTC)]
    assert last_before(times, pre_decision_cutoff(date(2027, 3, 17))) == times[0]


def test_final_snapshot_est_includes_1830z():
    # Jan 27 2027 (EST): decision 19:00Z, so 18:30Z is still pre-decision.
    times = [datetime(2027, 1, 27, 18, 30, tzinfo=UTC), datetime(2027, 1, 27, 19, 1, tzinfo=UTC)]
    assert last_before(times, pre_decision_cutoff(date(2027, 1, 27))) == times[0]


def test_market_close_earlier_than_decision_wins():
    close = datetime(2027, 1, 27, 18, 55, tzinfo=UTC)
    assert pre_decision_cutoff(date(2027, 1, 27), close) == close
    times = [datetime(2027, 1, 27, 18, 50, tzinfo=UTC), datetime(2027, 1, 27, 18, 57, tzinfo=UTC)]
    assert last_before(times, pre_decision_cutoff(date(2027, 1, 27), close)) == times[0]


def test_no_snapshot_before_cutoff():
    assert last_before([datetime(2027, 1, 28, tzinfo=UTC)], pre_decision_cutoff(date(2027, 1, 27))) is None


def test_parse_utc_variants():
    assert parse_utc("2027-01-27T19:05:00Z") == datetime(2027, 1, 27, 19, 5, tzinfo=UTC)
    assert parse_utc("2026-11-30T23:33:30.975847Z").microsecond == 975847
    assert parse_utc("2027-01-27T14:00:00-05:00") == datetime(2027, 1, 27, 19, 0, tzinfo=UTC)
    with pytest.raises(ValueError):
        parse_utc("2027-01-27T19:05:00")


def test_to_iso_rejects_naive():
    with pytest.raises(ValueError):
        to_iso(datetime(2027, 1, 1))


def test_stale():
    now = datetime(2027, 1, 4, 15, 0, tzinfo=UTC)
    assert not is_stale(now - timedelta(minutes=59), now, 3600)
    assert is_stale(now - timedelta(minutes=61), now, 3600)
