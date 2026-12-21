"""Friction band and comparison labels. SYNTHETIC DATA ONLY."""

from datetime import date, timedelta

import pytest

from macropricer import compare as cmp
from macropricer.friction import friction_band, kalshi_taker_fee
from macropricer.futures_math import MeetingImplied
from macropricer.kalshi_math import implied_distribution
from macropricer.models import Meeting

from .conftest import T0, event, five_bucket, outcome

MTG = Meeting(date(2027, 1, 26), date(2027, 1, 27))


def fut(move, amp=1.0, as_of=T0):
    return MeetingImplied(MTG, "next_month", 4.14, 4.14 + move / 100, move, "ZQG27", as_of, amp)


def two_bucket(hold, hike):
    return [outcome("S-H0", "Fed maintains rate", 0, *hold), outcome("S-H25", "Hike 25bps", 25, *hike)]


def test_taker_fee():
    assert kalshi_taker_fee(0.5) == pytest.approx(0.0175)
    assert kalshi_taker_fee(0.0) == 0.0


def test_band_by_hand():
    # Two buckets, mids 0.20 / 0.80 (spreads 0.02 -> half 0.01), raw sum 1.
    # E = 20. Sensitivities: |0-20|/1 = 20, |25-20|/1 = 5.
    # spread_bp = 20*0.01 + 5*0.01 = 0.25
    # fee per contract = 0.07*0.2*0.8 = 0.0112 for both
    # fee_bp = 20*0.0112 + 5*0.0112 = 0.28
    # futures tick = 0.005*100*1.0 = 0.5
    k = implied_distribution(event(two_bucket((0.19, 0.21), (0.79, 0.81))))
    assert k.expected_move_bp == pytest.approx(20.0)
    b = friction_band(k, fut(20.0))
    assert b.kalshi_spread_bp == pytest.approx(0.25)
    assert b.kalshi_fee_bp == pytest.approx(0.28)
    assert b.futures_tick_bp == pytest.approx(0.5)
    assert b.total_bp == pytest.approx(1.03)


def test_tick_amplified_for_same_month():
    k = implied_distribution(event(two_bucket((0.19, 0.21), (0.79, 0.81))))
    assert friction_band(k, fut(20.0, amp=7.75)).futures_tick_bp == pytest.approx(3.875)


def test_within_and_exceeds():
    k = implied_distribution(event(two_bucket((0.19, 0.21), (0.79, 0.81))))  # E = 20, band 1.03
    assert cmp.compare(k, T0, fut(19.5)).label == cmp.WITHIN
    c = cmp.compare(k, T0, fut(17.0))
    assert c.label == cmp.EXCEEDS and c.gap_bp == pytest.approx(3.0)


def test_one_sided_book_widens_band_instead_of_hiding():
    k = implied_distribution(event(two_bucket((0.19, 0.21), (0.79, None))))
    b = friction_band(k, fut(20.0))
    assert b.kalshi_spread_bp > 0.25


def test_quotes_too_far_apart_not_comparable():
    k = implied_distribution(event(two_bucket((0.19, 0.21), (0.79, 0.81))))
    c = cmp.compare(k, T0, fut(10.0, as_of=T0 - timedelta(minutes=16)))
    assert c.status == "not_comparable" and c.label is None
    assert c.gap_bp == pytest.approx(10.0)  # still shown, just not labeled


def test_quotes_inside_window_ok():
    k = implied_distribution(event(two_bucket((0.19, 0.21), (0.79, 0.81))))
    c = cmp.compare(k, T0, fut(20.0, as_of=T0 - timedelta(minutes=14)))
    assert c.status == "ok"


def test_incomplete_kalshi():
    o = five_bucket()
    o[2] = outcome("SYN-27JAN-H0", "Fed maintains rate", 0, None, None)
    c = cmp.compare(implied_distribution(event(o)), T0, fut(20.0))
    assert c.status == "incomplete" and c.gap_bp is None


def test_missing_futures():
    k = implied_distribution(event(five_bucket()))
    f = MeetingImplied(MTG, None, 4.14, None, None, None, None, None, flags=["missing_contract"])
    c = cmp.compare(k, T0, f)
    assert c.status == "incomplete"
