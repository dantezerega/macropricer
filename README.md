# macropricer

Compares what prediction markets (Kalshi) and fed funds futures (CME ZQ) imply
for each upcoming FOMC decision, tests whether the gap exceeds trading
frictions, and logs the outcome.

## Status

- **Kalshi:** collecting since 2026-12-21, with Kalshi's permission as reported
  by the repository owner (see [docs/data-sources.md](docs/data-sources.md)).
  Snapshots are committed to `data/` by a scheduled GitHub Actions job.
- **CME fed funds futures:** public display needs a CME license. An inquiry is
  pending, so no futures data or values derived from it are collected or shown.

Tests run on synthetic data only.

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

## Collection switches

- `COLLECTION_ENABLED` (repository variable): the snapshot job runs only when
  this is `true`. Set it to anything else to pause collection.
- `PUBLISH_FUTURES` (repository variable): futures are captured only when this
  is `true`, which needs a CME license. Default off.

Paper trades only. Not investment advice.
