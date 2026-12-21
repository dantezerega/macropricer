"""Source parsers on SYNTHETIC payloads shaped like the real responses."""

from datetime import date, datetime, timezone

import pytest

from macropricer.sources import SourceError
from macropricer.sources.fomc_calendar import parse_calendar
from macropricer.sources.futures import parse_manual
from macropricer.sources.kalshi import parse_event, parse_market
from macropricer.sources.nyfed import parse_effr

NOW = datetime(2027, 1, 4, 15, 0, tzinfo=timezone.utc)


def mkt(ticker, sub, bid, bid_sz, ask, ask_sz, status="active"):
    return {
        "ticker": ticker, "yes_sub_title": sub, "status": status,
        "yes_bid_dollars": bid, "yes_bid_size_fp": bid_sz,
        "yes_ask_dollars": ask, "yes_ask_size_fp": ask_sz,
        "last_price_dollars": "0.5000", "volume_fp": "10.00", "open_interest_fp": "5.00",
        "rules_primary": "SYNTHETIC", "rules_secondary": "SYNTHETIC",
        "close_time": "2027-01-27T18:59:00Z",
    }


def test_market_empty_sides_become_none():
    q = parse_market(mkt("S-27JAN-C25", "Cut 25bps", "0.0000", "0.00", "0.0100", "500.00"))
    assert q.yes_bid is None and q.yes_ask == pytest.approx(0.01)
    q = parse_market(mkt("S-27JAN-H25", "Hike 25bps", "0.5500", "10.00", "1.0000", "0.00"))
    assert q.yes_bid == pytest.approx(0.55) and q.yes_ask is None


def test_event_parse_skips_inactive_and_reads_date():
    e = {
        "event_ticker": "S-27JAN", "strike_date": "2027-01-27T19:00:00Z", "mutually_exclusive": True,
        "markets": [
            mkt("S-27JAN-H0", "Fed maintains rate", "0.4000", "1", "0.4100", "1"),
            mkt("S-27JAN-H25", "Hike 25bps", "0.5500", "1", "0.5600", "1"),
            mkt("S-27JAN-C25", "Cut 25bps", "0.0000", "0", "0.0100", "1", status="finalized"),
        ],
    }
    ev = parse_event(e, NOW)
    assert ev.meeting_date == date(2027, 1, 27)
    assert [o.ticker for o in ev.outcomes] == ["S-27JAN-H0", "S-27JAN-H25"]
    assert ev.close_time == datetime(2027, 1, 27, 18, 59, tzinfo=timezone.utc)


def test_event_with_no_active_markets_raises():
    with pytest.raises(SourceError):
        parse_event({"event_ticker": "S", "strike_date": "2027-01-27T19:00:00Z", "markets": []}, NOW)


def test_effr_parse():
    data = {"refRates": [
        {"effectiveDate": "2027-01-04", "type": "EFFR", "percentRate": 4.14, "targetRateFrom": 4.00, "targetRateTo": 4.25},
        {"effectiveDate": "2026-12-31", "type": "EFFR", "percentRate": 4.20, "targetRateFrom": 4.00, "targetRateTo": 4.25},
    ]}
    obs = parse_effr(data)
    assert [o.date for o in obs] == [date(2026, 12, 31), date(2027, 1, 4)]
    assert obs[-1].effr == 4.14 and obs[-1].target_high == 4.25


def test_effr_empty_raises():
    with pytest.raises(SourceError):
        parse_effr({"refRates": []})


CAL_HTML = """
<div class="panel-heading"><h4>2027 FOMC Meetings</h4></div>
<div class="fomc-meeting__month col-xs-5"><strong>January</strong></div>
<div class="fomc-meeting__date col-xs-4">26-27</div>
<div class="fomc-meeting__month col-xs-5"><strong>March</strong></div>
<div class="fomc-meeting__date col-xs-4">16-17*</div>
<div class="fomc-meeting__month col-xs-5"><strong>Apr/May</strong></div>
<div class="fomc-meeting__date col-xs-4">30-1</div>
<div class="fomc-meeting__month col-xs-5"><strong>August</strong></div>
<div class="fomc-meeting__date col-xs-4">22 (notation vote)</div>
<div class="fomc-meeting__month col-xs-5"><strong>Dec/Jan</strong></div>
<div class="fomc-meeting__date col-xs-4">31-1</div>
<div class="panel-heading"><h4>2026 FOMC Meetings</h4></div>
<div class="fomc-meeting__month col-xs-5"><strong>December</strong></div>
<div class="fomc-meeting__date col-xs-4">8-9*</div>
"""  # SYNTHETIC: structure mimics federalreserve.gov, dates partly invented


def test_calendar_parse():
    ms = parse_calendar(CAL_HTML)
    got = [(m.start_date, m.decision_date, m.has_sep) for m in ms]
    assert got == [
        (date(2026, 12, 8), date(2026, 12, 9), True),
        (date(2027, 1, 26), date(2027, 1, 27), False),
        (date(2027, 3, 16), date(2027, 3, 17), True),
        (date(2027, 4, 30), date(2027, 5, 1), False),
        (date(2027, 12, 31), date(2028, 1, 1), False),
    ]


def test_calendar_rejects_unknown_format():
    bad = '<h4>2027 FOMC Meetings</h4><div class="fomc-meeting__month"><strong>June</strong></div><div class="fomc-meeting__date">TBD</div>'
    with pytest.raises(ValueError):
        parse_calendar(bad)


def test_manual_futures_parse():
    q = parse_manual({"source": "SYNTHETIC", "kind": "settlement", "quotes": [
        {"contract": "ZQF27", "price": 95.8125, "as_of": "2027-01-04T21:00:00Z"}]})
    assert q[(2027, 1)].contract == "ZQF27" and q[(2027, 1)].price == 95.8125


@pytest.mark.parametrize("bad", [
    {"source": "S", "kind": "settlement", "quotes": [{"contract": "ZQF27", "price": 4.1875, "as_of": "2027-01-04T21:00:00Z"}]},
    {"source": "S", "kind": "guess", "quotes": []},
    {"source": "S", "kind": "manual", "quotes": [
        {"contract": "ZQF27", "price": 95.8, "as_of": "2027-01-04T21:00:00Z"},
        {"contract": "ZQF27", "price": 95.9, "as_of": "2027-01-04T21:00:00Z"}]},
    {"kind": "manual", "quotes": []},
])
def test_manual_futures_rejects_bad(bad):
    with pytest.raises(SourceError):
        parse_manual(bad)
