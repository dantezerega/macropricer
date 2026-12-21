# Data sources

Checked 2026-12-21. Re-check before relying on any of this.

## Kalshi (prediction market)

- REST host: `https://external-api.kalshi.com/trade-api/v2` (recommended);
  `https://api.elections.kalshi.com/trade-api/v2` still supported.
  [API environments](https://docs.kalshi.com/getting_started/api_environments)
- Market data needs no authentication. Unauthenticated requests have separate,
  unpublished rate limits; back off on 429.
  [Rate limits](https://docs.kalshi.com/getting_started/rate_limits)
- Responses are cached and "can lag the exchange by several seconds".
- Series used: `KXFEDDECISION`, mutually exclusive outcomes per meeting
  (Cut >25, Cut 25, Hold, Hike 25, Hike >25). `KXFED` (cumulative "upper bound
  above X%" ladder) is a possible cross-check, not used yet.
- Settles on the FOMC target range as published by the Fed. If the meeting is
  cancelled, "Fed maintains rate" resolves Yes.
  [Contract terms](https://assets.kalshi.com/contract_terms/FEDDECISION.pdf)
- Close time: the terms PDF says 1:55 p.m. ET; the API's `close_time` for
  KXFEDDECISION-27JAN is 18:59Z (1:59 p.m. ET). The code uses the API value.
- History: 1-minute candlesticks with bid/ask OHLC (no sizes) exist for live
  and archived markets.
  [Candlesticks](https://docs.kalshi.com/api-reference/market/get-market-candlesticks)
- **Fees: not verified.** The fee schedule PDF
  (https://kalshi.com/docs/kalshi-fee-schedule.pdf) returned HTTP 429 to every
  automated request. The series reports `fee_type: quadratic_with_maker_fees`,
  `fee_multiplier: 1`. The code uses taker fee = 0.07 × P × (1 − P) per contract
  from secondary sources, flagged as unverified.
- **Terms of use: storing and sharing are prohibited without written permission.**
  [Kalshi Developer Agreement v1.1](https://kalshi-public-docs.s3.amazonaws.com/Kalshi-Developer-Agreement.pdf)
  (served from Kalshi's public document store, last modified 2023-11-09;
  docs.kalshi.com says API use binds you to it):
  - s3: "Use of Kalshi APIs is expressly limited to facilitating a members own
    trading on the Exchange; all other usages are disallowed".
  - s3.1 prohibits "Collecting, caching, aggregating, or storing data or content
    accessed via the API except for purposes of facilitating your own trading on
    Kalshi. You may not share such data or content with third parties in any
    manner without prior written authorization from Kalshi."
  - s3.5 prohibits access "for any other benchmarking or competitive purposes".
  - s6.4 requires prior written approval for public disclosures relating to Kalshi.
  - Kalshi's separate website data terms could not be read (kalshi.com returned 429).
  - **Authorization:** the repository owner reports that Kalshi gave
    permission (recorded 2026-12-21). The wording and scope of that permission
    are held by the owner and should be quoted here. Collection is on from
    that date. Request draft: `kalshi-permission-request.md`.

## Fed funds futures (CME ZQ)

- No free source allows automated collection *and* public republication:
  - cmegroup.com blocks automated access and its Data Terms of Use prohibit scraping.
  - Yahoo Finance's endpoint works, but Yahoo's terms prohibit automated
    collection (2(d)(9)), aggregated data feeds (2(d)(10)) and redistribution
    without permission (2(h)).
  - Licensed routes: CME DataMine, the CME delayed feed, or vendors such as
    Databento. Public display needs a CME license. A 2024 CME fee list showed
    "Public Website (Delayed Only)" at about $113 per website; current fee unconfirmed.
  - Derived values (implied rates) may also fall under CME licensing; unconfirmed.
- **Current state:** futures are not captured by the scheduled job and not
  published (`PUBLISH_FUTURES=false`). A hand-maintained, git-ignored JSON
  file (`data/futures_manual/`) can be used locally. See `cme-license-inquiry.md`.
- Tick: a broker spec page gives 0.005 (½ bp) for all months; CME material
  says the expiring month trades in 0.0025. **Not verified at CME** (site
  unreachable). The code uses 0.005, which gives the wider band.

## EFFR and target range

- New York Fed Markets API, no key:
  `https://markets.newyorkfed.org/api/rates/unsecured/effr/last/{n}.json`.
  Returns EFFR, percentiles, volume and the target range per business day.
  Each fixing is published the next business day.
- FRED (`EFFR`, `DFEDTARL`, `DFEDTARU`) is a backup; needs `FRED_API_KEY`.
  Not wired in yet.

## FOMC meeting dates

- https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm, parsed
  from HTML. Handles cross-month meetings ("Apr/May 30-1"), SEP markers (*),
  and skips notation votes / unscheduled entries.
- Discrepancy found: the Fed page lists 2027's last meeting as Nov 16-17;
  Kalshi lists a KXFEDDECISION-27DEC event dated Dec 8, 2027.
