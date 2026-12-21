"""Methodology parameters.

Every value here is a stated assumption and is shown on the methodology page.
Values marked ``*_VERIFIED = False`` could not be confirmed against the primary
source when written; see the note next to each.
"""

# --- Kalshi -----------------------------------------------------------------

# Open-ended buckets such as "Hike >25bps" are valued at the threshold plus
# this many bp (so ">25bp" counts as 50bp).
OPEN_BUCKET_EXTRA_BP = 25

# A book whose yes ask minus yes bid is at least this wide (in dollars) is
# flagged "wide".
WIDE_SPREAD_DOLLARS = 0.05

# Kalshi taker fee per contract = coef * P * (1 - P), before rounding.
# Source: secondary reports of https://kalshi.com/docs/kalshi-fee-schedule.pdf
# (the PDF itself returned HTTP 429 on every attempt). The KXFEDDECISION series
# reports fee_type "quadratic_with_maker_fees", fee_multiplier 1.
KALSHI_TAKER_FEE_COEF = 0.07
KALSHI_FEE_VERIFIED = False

# --- Fed funds futures (CME ZQ) ---------------------------------------------

# One tick, in price points. 0.005 = 0.5bp of rate. A broker spec page lists
# 0.005 for all months; CME says the expiring month trades in 0.0025. We use
# the larger tick everywhere, which gives a wider (more conservative) band.
ZQ_TICK = 0.005
ZQ_TICK_VERIFIED = False

# A meeting is "late-month" when the post-meeting share of the month is under
# half, i.e. the amplification N / (N - d) exceeds this. For late-month
# meetings we read r_post from the next month's contract if that month has no
# scheduled meeting.
LATE_MONTH_AMPLIFICATION = 2.0

# --- Comparison -------------------------------------------------------------

# Kalshi and futures quotes are compared only if captured within this window.
PAIRING_WINDOW_SECONDS = 15 * 60

# Data older than this is labeled stale on the site.
STALE_AFTER_SECONDS = {
    "kalshi": 60 * 60,
    "futures": 26 * 60 * 60,  # end-of-day settlements are ~1 business day old
    "effr": 4 * 24 * 60 * 60,  # published next business day; covers long weekends
}
