# macropricer

Compares what prediction markets (Kalshi) and fed funds futures (CME ZQ) imply
for each upcoming FOMC decision, tests whether the gap exceeds trading
frictions, and logs the outcome.

## Status

**Data collection is off, and this repository contains no market data.**

- **Kalshi:** the Developer Agreement (v1.1, s3.1) prohibits storing or sharing
  API data without Kalshi's written authorization. A request is pending.
- **CME fed funds futures:** public display needs a CME license. An inquiry is
  pending.

Until both are resolved, this repo holds only the code, the tests (all on
synthetic data) and the documentation. See [docs/data-sources.md](docs/data-sources.md).

## Layout

| Path | What |
|---|---|
| `pipeline/macropricer/` | Data sources, futures and Kalshi math, friction band, comparison, snapshot storage, site export |
| `pipeline/tests/` | pytest suite (synthetic data only) |
| `pipeline/scripts/` | `snapshot.py` (scheduled job), `export_site.py`, `worked_example.py` |
| `.github/workflows/` | `test.yml` (runs on push), `snapshot.yml` (off; see below) |
| `docs/` | Data sources and terms, stored data format, draft licensing requests |
| `views/` | Trade view template (paper trades only) |

## Run the tests

```sh
python -m venv .venv
.venv/bin/pip install -r pipeline/requirements.txt   # Windows: .venv\Scripts\pip
cd pipeline && ../.venv/bin/python -m pytest -q
```

## Turning collection on (only after written authorization)

1. Remove the `data/` lines from `.gitignore`.
2. Restore the `schedule:` block in `.github/workflows/snapshot.yml`.
3. Set the repository variable `COLLECTION_ENABLED=true`
   (Settings, then Secrets and variables, then Actions, then Variables).
4. Futures stay unpublished unless `PUBLISH_FUTURES=true` is also set, which
   needs a CME license.

Paper trades only. Not investment advice.
