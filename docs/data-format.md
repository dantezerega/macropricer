# Stored data

All raw files are append-only JSON Lines; existing lines are never edited.

| Path | Contents | Written by |
|---|---|---|
| `data/snapshots/YYYY/MM/YYYY-MM-DD.jsonl` | One raw snapshot per run (UTC date) | snapshot job |
| `data/effr.jsonl` | One line per EFFR fixing date | snapshot job |
| `data/rules/<event>.jsonl` | Kalshi rules text, new line only when it changes | snapshot job |
| `data/outcomes.jsonl` | Actual decision per tracked meeting | snapshot job |
| `data/reference/fomc_meetings.json` | Current FOMC schedule (overwritten) | snapshot job |
| `data/site/*.json` | Derived site data (overwritten) | export |
| `data/futures_manual/*.json` | Hand-entered futures quotes (git-ignored) | you |

## Snapshot record (schema 1)

Example with synthetic values:

```json
{
  "schema": 1,
  "captured_at": "2026-12-21T23:22:33Z",
  "code_version": "abc123def456",
  "kalshi": {"ok": true, "as_of": "...", "events": [{
      "event_ticker": "KXFEDDECISION-27JAN", "meeting_date": "2027-01-27",
      "close_time": "2027-01-27T18:59:00Z", "mutually_exclusive": true, "notes": [],
      "outcomes": [{"ticker": "...", "label": "Hike 25bps", "bid": 0.55, "ask": 0.56,
                    "bid_size": 1200.0, "ask_size": 800.0, "last": 0.56,
                    "volume": 50000.0, "open_interest": 30000.0}]}]},
  "effr": {"ok": true, "latest": {"date": "2026-12-18", "effr": 4.14, "target_low": 4.0, "target_high": 4.25, "source": "NY Fed"}},
  "fomc_calendar": {"ok": true},
  "futures": {"ok": false, "published": false, "error": "futures not published pending CME data licensing"},
  "views": {"2027-01-fomc.md": "<sha256>"}
}
```

- A failed source is `{"ok": false, "error": "..."}`. Nothing is filled in.
- `bid` / `ask` are `null` when that side of the book is empty.
- Snapshots store raw inputs only. `export_site.py` recomputes every derived
  number with the current code, so a methodology fix applies to all history.
  `code_version` records which code captured each snapshot.

## Site data

- `latest.json`: source status (as-of time, stale flag, last error), latest
  EFFR, stated assumptions, next meeting, and each upcoming meeting's latest
  summary and history.
- `meetings/<date>.json`: outcome table, history, final pre-decision snapshot
  (last capture before the earlier of 2 p.m. ET and the Kalshi close),
  outcome, view file with its capture history, rules text.
- `track_record.json`: every decided meeting with final pre-decision values,
  actual move and errors, plus sample size.

## Size

About 4.4 KB per snapshot and ~35 runs a day (more on decision days), so
roughly 55 MB a year of snapshots in git.
