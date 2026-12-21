"""Futures math against hand-worked cases. SYNTHETIC DATA ONLY."""

from datetime import date, timedelta

import pytest

from macropricer.futures_math import (
    amplification,
    implied_average_rate,
    implied_path,
    month_average,
    solve_r_post,
    two_outcome_probabilities,
)
from macropricer.models import Meeting

from .conftest import fq, spot

approx = lambda x: pytest.approx(x, abs=1e-9)


def test_implied_average_rate():
    assert implied_average_rate(95.8125) == approx(4.1875)


def test_formula_round_trip_early_month():
    # June: N = 30, decision June 9, so d = 9. r_pre 4.00, r_post 4.25.
    # avg = (9*4.00 + 21*4.25)/30 = (36 + 89.25)/30 = 4.175
    avg = month_average(9, 30, 4.00, 4.25)
    assert avg == approx(4.175)
    # r_post = (30*4.175 - 9*4.00)/21 = (125.25 - 36)/21 = 89.25/21 = 4.25
    assert solve_r_post(avg, 9 * 4.00, 9, 30) == approx(4.25)
    assert amplification(9, 30) == approx(30 / 21)


def test_solve_rejects_last_day():
    with pytest.raises(ValueError):
        solve_r_post(4.0, 31 * 4.0, 31, 31)


def test_early_month_meeting_same_month():
    # Only a June 9 meeting; July has no meeting but the meeting is early, so
    # the same-month method is used. Price for avg 4.175 = 95.825.
    mtg = Meeting(date(2027, 6, 8), date(2027, 6, 9))
    res = implied_path([mtg], {(2027, 6): fq(2027, 6, 95.825)}, spot(4.00), as_of=date(2027, 6, 1))
    r = res[0]
    assert r.method == "same_month"
    assert r.r_pre == approx(4.00)
    assert r.r_post == approx(4.25)
    assert r.move_bp == approx(25.0)
    assert r.amplification == approx(30 / 21)
    assert r.flags == []


def test_late_month_meeting_uses_next_month():
    # Jan 27 decision: N = 31, d = 27, amplification 31/4 = 7.75.
    # Path 4.14 -> 4.39. Jan avg = (27*4.14 + 4*4.39)/31 = 129.34/31.
    jan_avg = (27 * 4.14 + 4 * 4.39) / 31
    quotes = {(2027, 1): fq(2027, 1, 100 - jan_avg), (2027, 2): fq(2027, 2, 95.61)}
    mtg = Meeting(date(2027, 1, 26), date(2027, 1, 27))
    r = implied_path([mtg], quotes, spot(4.14), as_of=date(2027, 1, 1))[0]
    assert r.method == "next_month"
    assert r.contract == "ZQG27"
    assert r.r_post == approx(4.39)
    assert r.move_bp == approx(25.0)
    assert r.amplification == 1.0
    assert r.alternative_move_bp == pytest.approx(25.0, abs=1e-6)


def test_late_month_next_month_has_meeting_is_flagged():
    # Oct 27 and Nov 17 meetings: Oct is late but Nov has a meeting, so the
    # same-month method is used and flagged, amplification 31/4.
    oct_ = Meeting(date(2027, 10, 26), date(2027, 10, 27))
    nov = Meeting(date(2027, 11, 16), date(2027, 11, 17))
    oct_avg = (27 * 4.00 + 4 * 3.75) / 31
    quotes = {(2027, 10): fq(2027, 10, 100 - oct_avg), (2027, 11): fq(2027, 11, 96.30)}
    r = implied_path([oct_, nov], quotes, spot(4.00, date(2027, 9, 30)), as_of=date(2027, 10, 1))[0]
    assert r.method == "same_month"
    assert "late_month_amplified" in r.flags
    assert r.amplification == approx(7.75)
    assert r.move_bp == approx(-25.0)


def test_no_change():
    # Flat path at 4.14: every contract at 95.86.
    mtg = Meeting(date(2027, 1, 26), date(2027, 1, 27))
    quotes = {(2027, 1): fq(2027, 1, 95.86), (2027, 2): fq(2027, 2, 95.86)}
    r = implied_path([mtg], quotes, spot(4.14), as_of=date(2027, 1, 1))[0]
    assert r.move_bp == approx(0.0)
    assert r.alternative_move_bp == approx(0.0)


def test_consecutive_meeting_months_chain(schedule_2027):
    # Path: 4.00 until Mar 17, 4.25 until Apr 28, 4.50 after.
    # Jan meeting (Jan 27) holds at 4.00: Feb contract = 96.00.
    # Mar avg = (17*4.00 + 14*4.25)/31 = 127.5/31
    # Apr avg = (28*4.25 + 2*4.50)/30 = 128/30
    # May has no meeting: May contract = 95.50.
    mar_avg = 127.5 / 31
    apr_avg = 128 / 30
    quotes = {
        (2027, 1): fq(2027, 1, 96.00),
        (2027, 2): fq(2027, 2, 96.00),
        (2027, 3): fq(2027, 3, 100 - mar_avg),
        (2027, 4): fq(2027, 4, 100 - apr_avg),
        (2027, 5): fq(2027, 5, 95.50),
    }
    res = implied_path(schedule_2027, quotes, spot(4.00), as_of=date(2027, 1, 1))
    jan, mar, apr = res[0], res[1], res[2]
    assert jan.method == "next_month" and jan.move_bp == approx(0.0)
    # Mar: amplification 31/14 > 2, but April has a meeting -> same month, flagged.
    assert mar.method == "same_month"
    assert "late_month_amplified" in mar.flags
    assert mar.r_pre == approx(4.00)
    assert mar.r_post == approx(4.25)
    assert mar.move_bp == approx(25.0)
    # Apr: chained r_pre from March, May has no meeting -> next month.
    assert apr.method == "next_month"
    assert apr.r_pre == approx(4.25)
    assert apr.r_post == approx(4.50)
    assert apr.move_bp == approx(25.0)
    # June has no quote: not computed, and everything after is chain_broken.
    assert "missing_contract" in res[3].flags and res[3].move_bp is None
    assert all("chain_broken" in r.flags for r in res[4:])


def test_realized_days_in_current_month():
    # As of Mar 10, Mar 1-9 fixings were 4.10 (business days only; weekends
    # carry forward). Latest EFFR 4.12. Meeting Mar 17, path to 4.37.
    # pre_sum = 9*4.10 + 8*4.12 = 69.86; avg = (69.86 + 14*4.37)/31
    realized = {}
    d = date(2027, 3, 1)
    while d < date(2027, 3, 10):
        if d.weekday() < 5:
            realized[d] = 4.10
        d += timedelta(days=1)
    avg = (69.86 + 14 * 4.37) / 31
    mtg = Meeting(date(2027, 3, 16), date(2027, 3, 17))
    apr = Meeting(date(2027, 4, 27), date(2027, 4, 28))  # forces same-month
    r = implied_path(
        [mtg, apr], {(2027, 3): fq(2027, 3, 100 - avg)}, spot(4.12, date(2027, 3, 9)),
        as_of=date(2027, 3, 10), realized=realized,
    )[0]
    assert r.r_post == approx(4.37)
    assert r.move_bp == approx(25.0)


def test_missing_realized_fixing_flags_and_breaks_chain():
    # No fixings supplied for Mar 1-9: never filled in; meeting flagged, chain stops.
    mtg = Meeting(date(2027, 3, 16), date(2027, 3, 17))
    apr = Meeting(date(2027, 4, 27), date(2027, 4, 28))
    res = implied_path([mtg, apr], {(2027, 3): fq(2027, 3, 95.80)}, spot(4.12), as_of=date(2027, 3, 10), realized={})
    assert res[0].move_bp is None and "missing_effr_fixings" in res[0].flags
    assert "chain_broken" in res[1].flags


def test_missing_fixings_only_drop_cross_check_when_next_month_used():
    mtg = Meeting(date(2027, 1, 26), date(2027, 1, 27))
    quotes = {(2027, 1): fq(2027, 1, 95.86), (2027, 2): fq(2027, 2, 95.61)}
    r = implied_path([mtg], quotes, spot(4.14), as_of=date(2027, 1, 4), realized={})[0]
    assert r.method == "next_month" and r.move_bp == approx(25.0)
    assert r.alternative_move_bp is None


def test_decision_on_last_day_of_month():
    # Decision Mar 31: new rate effective Apr 1, so March is all pre-meeting.
    mtg = Meeting(date(2027, 3, 30), date(2027, 3, 31))
    r = implied_path([mtg], {(2027, 3): fq(2027, 3, 95.86), (2027, 4): fq(2027, 4, 95.61)}, spot(4.14), as_of=date(2027, 3, 1))[0]
    assert r.method == "next_month"
    assert r.move_bp == approx(25.0)


def test_past_meetings_skipped(schedule_2027):
    res = implied_path(schedule_2027, {}, spot(), as_of=date(2027, 1, 28))
    assert res[0].meeting.decision_date == date(2027, 3, 17)


@pytest.mark.parametrize(
    "move,expected",
    [(18.0, {0: 0.28, 25: 0.72}), (-10.0, {-25: 0.4, 0: 0.6}), (25.0, {25: 1.0}), (0.0, {0: 1.0}), (-30.0, {-50: 0.2, -25: 0.8})],
)
def test_two_outcome_probabilities(move, expected):
    got = two_outcome_probabilities(move)
    assert got.keys() == expected.keys()
    for k in expected:
        assert got[k] == pytest.approx(expected[k])
