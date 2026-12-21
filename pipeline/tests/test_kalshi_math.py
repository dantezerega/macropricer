"""Kalshi probabilities, normalization, open-ended buckets, bad books. SYNTHETIC DATA ONLY."""

import pytest

from macropricer import kalshi_math as km

from .conftest import event, five_bucket, outcome


@pytest.mark.parametrize(
    "ticker,sub,move,open_",
    [
        ("X-27JAN-C26", "Cut >25bps", -50, True),
        ("X-27JAN-C25", "Cut 25bps", -25, False),
        ("X-27JAN-H0", "Fed maintains rate", 0, False),
        ("X-27JAN-H25", "Hike 25bps", 25, False),
        ("X-27JAN-H26", "Hike >25bps", 50, True),
        ("X-27JAN-C51", "Cut >50bps", -75, True),
    ],
)
def test_parse_outcome_move(ticker, sub, move, open_):
    assert km.parse_outcome_move(ticker, sub) == (move, open_)


def test_open_bucket_assumption_is_configurable():
    assert km.parse_outcome_move("X-H26", "Hike >25bps", extra_bp=50) == (75, True)


@pytest.mark.parametrize(
    "ticker,sub",
    [("X-27JAN-H25", "Cut 25bps"), ("X-27JAN-H25", "Hike 50bps"), ("X-27JAN-Z1", "?"), ("X-27JAN-H0", "Hike 25bps")],
)
def test_parse_outcome_move_rejects_mismatch(ticker, sub):
    with pytest.raises(ValueError):
        km.parse_outcome_move(ticker, sub)


def test_normalization_and_expected_move():
    # Mids: 0.01, 0.04, 0.40, 0.55, 0.04. Raw sum = 1.04.
    # Raw weighted = -50*.01 - 25*.04 + 0 + 25*.55 + 50*.04 = 14.25
    # E = 14.25 / 1.04 = 13.7019...
    res = km.implied_distribution(event(five_bucket()))
    assert res.complete
    assert res.raw_sum == pytest.approx(1.04)
    assert sum(res.probabilities.values()) == pytest.approx(1.0)
    assert res.probabilities["SYN-27JAN-H25"] == pytest.approx(0.55 / 1.04)
    assert res.expected_move_bp == pytest.approx(14.25 / 1.04)
    assert len(res.assumptions) == 2  # two open-ended buckets stated


def test_sum_below_one_is_normalized_up():
    # Mids 0.3, 0.6 -> raw 0.9; E = (0*0.3 + 25*0.6)/0.9 = 16.67
    o = [outcome("S-H0", "Fed maintains rate", 0, 0.29, 0.31), outcome("S-H25", "Hike 25bps", 25, 0.59, 0.61)]
    res = km.implied_distribution(event(o))
    assert res.raw_sum == pytest.approx(0.9)
    assert res.expected_move_bp == pytest.approx(15 / 0.9)


def test_uses_mid_not_last():
    o = outcome("S-H25", "Hike 25bps", 25, 0.40, 0.50)
    o = o.__class__(**{**o.__dict__, "last_price": 0.99})
    assert km.outcome_mid(o).mid == pytest.approx(0.45)


def test_one_sided_no_bid_bounded_at_zero():
    m = km.outcome_mid(outcome("S-C25", "Cut 25bps", -25, None, 0.01))
    assert m.mid == pytest.approx(0.005)
    assert m.half_spread == pytest.approx(0.005)
    assert km.NO_BID in m.flags


def test_one_sided_no_ask_bounded_at_one_and_wide():
    m = km.outcome_mid(outcome("S-H25", "Hike 25bps", 25, 0.84, None))
    assert m.mid == pytest.approx(0.92)
    assert m.half_spread == pytest.approx(0.08)
    assert km.NO_ASK in m.flags and km.WIDE in m.flags


def test_wide_book_flagged():
    m = km.outcome_mid(outcome("S-H0", "Fed maintains rate", 0, 0.10, 0.20))
    assert km.WIDE in m.flags and m.mid == pytest.approx(0.15)


def test_locked_book_usable():
    m = km.outcome_mid(outcome("S-H0", "Fed maintains rate", 0, 0.15, 0.15))
    assert m.usable and km.LOCKED in m.flags and m.half_spread == 0


def test_empty_book_makes_event_incomplete():
    o = five_bucket()
    o[0] = outcome("SYN-27JAN-C26", "Cut >25bps", -50, None, None, open_ended=True)
    res = km.implied_distribution(event(o))
    assert not res.complete and res.expected_move_bp is None
    assert any("empty" in i for i in res.issues)


def test_crossed_book_makes_event_incomplete():
    o = five_bucket(hold=(0.20, 0.15))
    res = km.implied_distribution(event(o))
    assert not res.complete
    assert any("crossed" in i for i in res.issues)


def test_not_mutually_exclusive_rejected():
    res = km.implied_distribution(event(five_bucket(), me=False))
    assert not res.complete


def test_sensitivity_matches_finite_difference():
    ev = event(five_bucket())
    res = km.implied_distribution(ev)
    base = res.expected_move_bp
    bumped = five_bucket(hold=(0.40, 0.42))  # hold mid +0.01
    res2 = km.implied_distribution(event(bumped))
    fd = (res2.expected_move_bp - base) / 0.01
    assert res.sensitivity("SYN-27JAN-H0") == pytest.approx(fd, rel=0.02)
