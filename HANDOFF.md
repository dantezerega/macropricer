# Handoff: macropricer

Written 2026-12-22 (about 01:30 UTC) for the next agent. Read this, then
`README.md`, `docs/data-sources.md` and `docs/data-format.md`.

## What this is

A public site comparing Kalshi's pricing of each upcoming FOMC decision with
CME fed funds futures (ZQ). It shows the gap, tests whether the gap exceeds
trading frictions, and logs outcomes. The audience is sales and trading
interviewers who give it 30 seconds on a phone; the method must survive a
rates trader's questions.

- Live: https://macropricer.vercel.app (Vercel project `macropricer`, team
  "flaarre's projects", Hobby plan; built from GitHub `main`, root `web/`, Node 22)
- Repo: https://github.com/dantezerega/macropricer (public), local `E:\repos\macropricer`

## Owner's rules (binding; they override any skill or tool default)

- Never invent, hardcode or silently fill market data. If a source fails, show
  the last good value with its timestamp and a visible "stale" label.
- Check current official docs before using any API, endpoint, ticker or contract term.
- Synthetic data only in tests, previews and the methodology example, always labeled SYNTHETIC.
- No order placement, trading credentials or account data anywhere.
- Never write the owner's trade views. `views/TEMPLATE.md` only; the owner writes `views/YYYY-MM-fomc.md`.
- Never use "arbitrage"; don't use "edge" or "mispricing" as a conclusion.
- Keep it small: no login, no chatbot, no unlisted features.
- Design: dense research note, tabular numerals, units on every number, ET
  times, light and dark, color never the only signal, no gradients, hero, stock
  icons or decorative animation. Accuracy, labeling and accessibility win over
  any design skill.
- Hashes and git history "support" a view's timing; never say "prove".
- Show the unverified Kalshi fee wherever it affects a number; the futures tick
  caveat only where futures are discussed.
- Tell the owner what was verified, assumed and could be wrong at each stop.
- **Ask before deploying, pushing, or anything outward-facing.** The owner
  approved each push and the first deploy explicitly; approval does not carry over.

## Private material: never publish

- `data/futures_manual/*.json` (except `example.json`) and everything in
  `local/` are git-ignored private files. They hold futures prices from a
  source whose terms forbid republishing, and a private worked example. Never
  copy their numbers into the repo, the site, screenshots, commit messages or
  this file. `web/scripts/check-output.mjs` reads these prices at check time
  and fails the build output if any appears.
- `.env.local` (root) holds a Vercel OIDC token written by `vercel link`. It is
  ignored by `.env*.local`; never commit or print it.

## Data status

- **Kalshi:** public API, no key. Collecting with Kalshi's permission
  (owner-confirmed 2026-12-21; the written permission is held by the owner).
  Series `KXFEDDECISION`.
- **CME futures:** not publishable until a CME license (draft inquiry in
  `docs/cme-license-inquiry.md`). `PUBLISH_FUTURES` is off, and the site runs
  in its Kalshi-only state (A). Atlanta Fed MPT was researched and rejected:
  it measures the three-month average rate from options, so it isn't comparable.
- **Unverified assumptions** (flags in `pipeline/macropricer/config.py`):
  Kalshi taker fee 0.07·P·(1−P); ZQ tick 0.005.

## Collection (GitHub Actions) — NEEDS ATTENTION

- `.github/workflows/snapshot.yml` runs on cron with `timezone: "America/New_York"`
  (syntax confirmed against GitHub docs) when repo variable `COLLECTION_ENABLED=true`.
- Only one run has ever happened: the manual run at 2026-12-21 23:49Z. **No
  scheduled run had fired by about 01:15Z** even though slots were due from
  00:07Z. Likely GitHub's first-schedule delay, but unconfirmed. First check:
  `gh run list -R dantezerega/macropricer --workflow snapshot.yml`.
  If there are still no schedule-triggered runs, investigate (for example, try
  plain UTC crons). The owner was offered a manual run
  (`gh workflow run snapshot.yml -R dantezerega/macropricer`) but hasn't
  answered; ask first.
- Until runs happen, the live site correctly labels Kalshi data "Stale".
- `gh` is at `C:\Program Files\GitHub CLI\gh.exe` (not on the bash PATH).
  Push with:
  `git -c credential.helper= -c "credential.helper=!'/c/Program Files/GitHub CLI/gh.exe' auth git-credential" push origin main`
  The bot commits to `main` often, so `git pull --rebase` first.

## Website architecture (web/)

- Next.js 16.5.3, React 19.3.1, zod 4, TypeScript 5.9. The server fetches
  `data/site/*.json` from raw.githubusercontent.com with 5-minute revalidation
  and zod validation. On failure, ISR keeps the last good page. A build falls
  back to the repo copy of `data/site`. Staleness and the countdown are
  computed in the browser.
- `FUTURES_COMPARISON=on` switches to state B, but only if the data itself has
  published futures. `SYNTHETIC_PREVIEW=1` is dev-only and compiled out of
  production builds.
- `web/vercel.json` `ignoreCommand` skips deploys for data-only commits.
- Pages: `/`, `/meetings/[date]`, `/track-record`, `/methodology`, 404.

## In progress: affectUI upgrade (UNCOMMITTED)

The owner asked to "use the affectui skill to upgrade the ui". Done so far,
uncommitted in the working tree:

- `web/components.json` added. Three Free affectUI clean-style items installed
  in `web/components/ui/`: `badge-clean`, `change-summary-clean`,
  `empty-state-clean`. Their source was reviewed and is byte-identical to the
  registry; they have no dependencies.
- All hand-made `.tag` labels are now `<Badge>`. Tones: Stale or No data →
  warning; Within frictions → neutral; Exceeds frictions → info; Not
  comparable or Incomplete → warning; book flags and "rebuilt" → neutral.
- New "What's changed" panel on Home (`components/MoveChanges.tsx`,
  `lib/changes.ts`, `tests/changes.test.ts`). It shows each meeting's Kalshi
  move change against the last snapshot at least 24 h before the latest one,
  or the first snapshot. Tones are always neutral and the words carry the
  direction.
- The track-record zero state uses `<EmptyState icon={null}>`; no stock icons.
- `--aui-*` tokens in `app/globals.css` map to the site palette. The row
  fade-in of `.ui-csc__row` is disabled, because the spec forbids decorative motion.
- The theme script now always sets `data-theme`, because affectUI switches on
  `[data-theme="dark"]`, and it follows system changes.
- `tsconfig.json`: `allowImportingTsExtensions` (so Node scripts can import `lib/*.ts`).
- Checks updated: `check-states.mjs` (100 checks, all pass; scans only visible
  text for banned words, since affectUI's inline CSS contains the word "edge")
  and `browser-check.mjs` (the stale selector is now `.facts .ui-bdgc`).
- **Verified:** 39 web tests; `tsc`; 100 state checks; browser checks (real 60, synthetic 60,
  stale 19, zero-history 15, all pass); production build plus `check:output` clean;
  affectUI checklist sweeps pass. Deliberate outside overrides in `globals.css`: the row
  fade-in is off (spec), a badge margin in phone table cells, and width limits on the
  change summary and empty state.
- **Remaining:** the owner reviews screenshots (`.taste-skill/look/auiA`, `auiB`),
  then approves committing and pushing (a push deploys).
- Pushing to `main` deploys automatically through Vercel's git integration
  (code changes build). Treat a push as a deploy and ask first.

## How to run and check

```sh
# pipeline
cd pipeline && ../.venv/Scripts/python -m pytest -q        # 86 tests
# web (in web/)
npm test                                                    # 39 tests incl. contrast, renderer, changes
npx tsc --noEmit
NEXT_DIST_DIR=.next-prod npx next build && node scripts/check-output.mjs .next-prod
# state checks: dev server on fixtures, then the checker
DATA_DIR="$(pwd -W)/.state-current" NEXT_DIST_DIR=.next-states npx next dev -p 3103
cp -r tests/fixtures/fresh .state-current   # the checker copies each state itself
node scripts/check-states.mjs http://localhost:3103
# browser checks (headless Edge/Chrome over CDP)
node scripts/browser-check.mjs http://localhost:3101 [--expect-stale] [--pages home,track-record]
```

- Usual local ports: 3101 real data; 3102 synthetic state B
  (`SYNTHETIC_PREVIEW=1 FUTURES_COMPARISON=on NEXT_DIST_DIR=.next-synthetic`);
  3103 fixtures.
- Shell notes: this is Windows. In Git Bash, prefix `vercel api` and `gh api`
  paths with `MSYS_NO_PATHCONV=1`, and don't pass `/path` arguments to scripts
  (`--pages home` maps to `/`). PowerShell needs `$env:X="..."`, not `X=...`.
- Regenerate synthetic data: `pipeline/scripts/make_synthetic_site.py`
  (preview), `make_state_fixtures.py` (fixtures), `make_methodology_example.py`
  (worked example).

## Other open items

- The footer has no contact links yet; the owner was asked and hasn't answered.
- If Kalshi's written permission wording is supplied, quote it in `docs/data-sources.md`.
- Known gap: at a 32 px default font size, 320 px pages overflow by 4–12 px.
- On Vercel Hobby, skipped builds still count toward deployment limits; decision
  days produce about 24 bot commits an hour for 2 hours.
- Installed skills used: `design-taste-frontend` (layout "spotlight", Instrument
  Sans), `affectui` (Free items only; no Pro key — never ask for or print one).
