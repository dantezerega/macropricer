# macropricer

Compares what prediction markets (Kalshi) and fed funds futures (CME ZQ) imply
for each upcoming FOMC decision, tests whether the gap exceeds trading
frictions, and logs the outcome.

## Status

- **Kalshi:** collecting since 2026-12-21, displayed with Kalshi's permission
  (see [docs/data-sources.md](docs/data-sources.md)). Snapshots are committed
  to `data/` by a scheduled GitHub Actions job.
- **CME fed funds futures:** public display needs a CME license. An inquiry is
  pending, so no futures data or values derived from it are collected or shown.
  The site runs in its Kalshi-only state until then.

Tests run on synthetic data only.

## Layout

| Path | What |
|---|---|
| `pipeline/macropricer/` | Data sources, futures and Kalshi math, friction band, comparison, snapshot storage, site export |
| `pipeline/tests/` | pytest suite (synthetic data only) |
| `pipeline/scripts/` | `snapshot.py` (scheduled job), `export_site.py`, `worked_example.py`, and generators for SYNTHETIC preview, fixture and worked-example data |
| `data/` | Append-only snapshots, rates, contract rules, outcomes; `data/site/` is the export the website reads |
| `web/` | Next.js website |
| `.github/workflows/` | `test.yml` (runs on push), `snapshot.yml` (scheduled collection) |
| `docs/` | Data sources and terms, stored data format, draft licensing requests |
| `views/` | Paper trade views, one per meeting, written by the owner (template only until then) |

## Pipeline

```sh
python -m venv .venv
.venv/bin/pip install -r pipeline/requirements.txt   # Windows: .venv\Scripts\pip
cd pipeline && ../.venv/bin/python -m pytest -q
```

Collection switches (repository variables):

- `COLLECTION_ENABLED`: the snapshot job runs only when this is `true`.
- `PUBLISH_FUTURES`: futures are captured only when this is `true`, which needs
  a CME license. Default off.

GitHub disables scheduled workflows in public repositories after 60 days with
no repository activity. The snapshot commits count as activity.

## Website

The site reads `data/site/*.json` from this repository at request time, on the
server, and revalidates every 5 minutes. Visitors' browsers never call GitHub,
and snapshot commits do not trigger a rebuild.

- If a fetch or schema check fails, the last good page keeps being served, with
  the data's original timestamps. Staleness and the countdown are computed in
  the browser from those timestamps.
- During a build, if the fetch fails, the build uses the copy of `data/site/` in
  the repository.

```sh
cd web
npm ci
npm run dev                  # http://localhost:3000, real data
npm test                     # unit, contrast and renderer tests
npm run build && npm run check:output   # production build, then scan .next
```

Run the dev servers below in a POSIX shell such as Git Bash. In PowerShell, set
each variable first with `$env:NAME="value";`.

- **Full-comparison preview (development only):**
  `SYNTHETIC_PREVIEW=1 FUTURES_COMPARISON=on npx next dev`. Every number is
  made up and labeled SYNTHETIC. A production build compiles this path out, and
  `check:output` fails if synthetic data appears in the build.
- **State checks:** run
  `DATA_DIR=.state-current NEXT_DIST_DIR=.next-states npx next dev -p 3103`,
  then `node scripts/check-states.mjs http://localhost:3103`. This covers the
  fresh, failed-source, missing-quote, one-snapshot, zero-history and
  decided-with-view states, and checks that displayed numbers match the JSON.
- **Browser checks:** `node scripts/browser-check.mjs <url>` checks console
  errors, 375 px overflow, light and dark mode, keyboard order and visible
  focus. Add `--expect-stale` to check the stale label.

Switches (server environment variables):

| Variable | Default | Effect |
|---|---|---|
| `FUTURES_COMPARISON` | off | `on` shows the full comparison, but only if the data itself has published futures |
| `DATA_BASE_URL` | this repo's raw `data/site` | Where the server fetches the export from |

## Deploying to Vercel (not done yet; needs the owner's approval)

1. In Vercel, choose **Add New → Project** and import `dantezerega/macropricer`.
2. Set **Root Directory** to `web`. Leave **Include files outside the root
   directory in the Build Step** on, because the build falls back to `../data/site`.
   The framework preset is Next.js and the Node.js version is 22.x.
3. Leave the environment variables unset. `FUTURES_COMPARISON` stays off until
   CME data is licensed.
4. `web/vercel.json` sets `ignoreCommand` to `scripts/vercel-ignore.sh`. That
   script skips a deployment when a commit changes only `data/`, which is the
   collection bot's commits. Any other change builds.
5. Deploy, then open the site and confirm the Kalshi timestamp matches the
   latest snapshot commit.

Canceled (skipped) builds still count toward Vercel's deployment limits. On
decision days the bot commits about every 5 minutes for 2 hours.

Paper trades only. Not investment advice.
