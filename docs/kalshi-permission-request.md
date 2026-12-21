# Draft email to Kalshi: permission to store and display market data

Send from the email on your Kalshi account, if you have one. Kalshi's API docs
and help centre list support contacts; check there for the right address
(for example a developer or data partnerships contact) before sending.

Subject: Request for written authorization: non-commercial display of FOMC market data

Hello,

I am building a small, non-commercial research website about how markets price
FOMC decisions. I would like written authorization under Section 3.1 of the
Kalshi Developer Agreement (v1.1) to store and publicly display data from your
public market data API for the KXFEDDECISION series.

What the site would do:

- Read public market data (best bid/ask, sizes, last price, volume, open
  interest, and the settlement rules text) for the next few FOMC decision
  events, a few times per hour and every five minutes in the two hours before
  a decision. No trading, no account data, no authenticated endpoints.
- Store those snapshots in a public GitHub repository so readers can check
  the history.
- Display the implied probability of each outcome (bid/ask midpoints,
  normalized), the implied expected move in basis points, bid/ask width, and
  a history chart, with Kalshi named as the source and a link to each market.
- Compare it, once licensed, with fed funds futures. The site does not claim
  that either market is mispriced.

It carries no advertising and charges nothing. I can adjust the scope,
frequency, attribution, or anything else you require, and I am happy to send
a preview before anything is public.

Could you let me know whether Kalshi can authorize this, and on what terms?
I would also welcome approval under Section 6.4 for the site's public
references to Kalshi.

Thank you,
[your name]
[link to the GitHub repository]
