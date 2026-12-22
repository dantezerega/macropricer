// Checks what the site renders for each display state, and that displayed
// numbers match the exported JSON. Uses the SYNTHETIC fixtures in
// tests/fixtures/ (made by pipeline/scripts/make_state_fixtures.py).
//
// Needs a dev server reading DATA_DIR=.state-current, e.g.
//   DATA_DIR=.state-current NEXT_DIST_DIR=.next-states npx next dev -p 3103
//   node scripts/check-states.mjs http://localhost:3103
import { cpSync, readFileSync, rmSync } from "node:fs";
import path from "node:path";
import { fmtBp, fmtCents, fmtCount, fmtDateTimeET, fmtPct, fmtRate } from "../lib/format.ts";
import { moveChanges } from "../lib/changes.ts";

const base = process.argv[2] ?? "http://localhost:3103";
const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"));
const fixtures = path.join(here, "..", "tests", "fixtures");
const current = path.join(here, "..", ".state-current");

let failures = 0;
let checks = 0;
const decode = (h) =>
  h.replace(/<!-- -->/g, "").replace(/&amp;/g, "&").replace(/&#x27;|&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, "<").replace(/&gt;/g, ">");
function expect(cond, msg) {
  checks += 1;
  if (!cond) {
    failures += 1;
    console.error(`  FAIL ${msg}`);
  }
}
async function get(p) {
  const res = await fetch(base + p, { cache: "no-store" });
  return { status: res.status, html: decode(await res.text()) };
}
function load(state) {
  rmSync(current, { recursive: true, force: true });
  cpSync(path.join(fixtures, state), current, { recursive: true });
  const read = (f) => JSON.parse(readFileSync(path.join(current, f), "utf8"));
  return { latest: read("latest.json"), track: read("track_record.json"), read };
}

function numbersMatch(html, s, where) {
  const k = s.kalshi;
  if (k.complete) expect(html.includes(fmtBp(k.expected_move_bp)), `${where}: headline ${fmtBp(k.expected_move_bp)}`);
  for (const o of k.outcomes) {
    expect(html.includes(fmtPct(o.probability)), `${where}: ${o.label} probability ${fmtPct(o.probability)}`);
    expect(html.includes(`${fmtCents(o.bid)} / ${fmtCents(o.ask)}`), `${where}: ${o.label} bid/ask`);
    expect(html.includes(fmtCount(o.volume)), `${where}: ${o.label} volume`);
  }
  expect(html.includes(fmtDateTimeET(k.as_of)), `${where}: quote time ${fmtDateTimeET(k.as_of)}`);
}

const banned = /arbitrage|\bedge\b|mispric/i;

const states = {
  async fresh({ latest }) {
    const { html } = await get("/");
    const s = latest.upcoming[0].latest;
    numbersMatch(html, s, "home");
    expect(html.includes(fmtRate(latest.effr.effr)), "home: EFFR value");
    expect(html.includes("Futures comparison pending data licensing"), "home: pending line (state A)");
    expect(!html.includes("Friction band"), "home: no gap cards in state A");
    expect(html.includes("gap"), "home: collection gap marked on chart");
    expect(!html.includes("Latest fetch failed"), "home: no failure note when fresh");
    const ch = moveChanges(latest.upcoming);
    expect(html.includes(ch.sinceLabel), `home: what's-changed reference time "${ch.sinceLabel}"`);
    for (const c of ch.changes) expect(html.includes(c.label) && html.includes(c.change), `home: change row ${c.label}: ${c.change}`);
    const m = await get(`/meetings/${latest.upcoming[0].decision_date}`);
    expect(m.status === 200, "meeting page loads");
    numbersMatch(m.html, s, "meeting");
    expect(m.html.includes("No view published."), "meeting: no-view state");
    const visible = (h) => h.replace(/<style[\s\S]*?<\/style>|<script[\s\S]*?<\/script>/g, "");
    expect(!banned.test(visible(html) + visible(m.html)), "no banned conclusion words in page text");
  },
  async "failed-source"({ latest }) {
    const { html } = await get("/");
    const st = latest.sources.kalshi;
    expect(html.includes(`Latest fetch failed at ${fmtDateTimeET(st.last_attempt)}`), "home: failure note with time");
    expect(html.includes(fmtDateTimeET(st.as_of)), "home: last good value keeps its own timestamp");
    numbersMatch(html, latest.upcoming[0].latest, "home (last good)");
  },
  async "missing-quote"({ latest }) {
    const { html } = await get("/");
    expect(html.includes("is incomplete, so no expected move is shown"), "home: incomplete readout");
    expect(html.includes("empty book"), "home: empty book flagged");
    expect(!html.includes(fmtBp(latest.upcoming[1].latest.kalshi.expected_move_bp) + "</span><span class=\"figure-label\""), "home: no headline number");
    const m = await get(`/meetings/${latest.upcoming[0].decision_date}`);
    expect(m.html.includes("Why no expected move"), "meeting: reason shown");
  },
  async "one-snapshot"() {
    const { html } = await get("/");
    expect(html.includes("One snapshot so far"), "home: single-snapshot chart message");
  },
  async "zero-history"() {
    const { html } = await get("/");
    expect(html.includes("No upcoming FOMC decision in the data yet"), "home: no-data state");
    const t = await get("/track-record");
    expect(t.html.includes("No FOMC decision has passed since collection began"), "track record: zero state");
    expect(t.html.includes("<strong class=\"num\">0</strong>"), "track record: sample size 0");
  },
  async decided({ track, read }) {
    const row = track.meetings[0];
    const t = await get("/track-record");
    expect(t.html.includes(fmtBp(row.kalshi_move_bp)), "track: Kalshi move");
    expect(t.html.includes(fmtBp(row.kalshi_error_bp)), "track: error");
    expect(t.html.includes(fmtBp(row.actual_move_bp, 0)), "track: actual");
    expect(t.html.includes(fmtDateTimeET(row.final_snapshot_at)), "track: final snapshot time");
    expect(t.html.includes("Sample size: <strong class=\"num\">1</strong>"), "track: sample size 1");
    const doc = read(`meetings/${row.decision_date}.json`);
    const m = await get(`/meetings/${row.decision_date}`);
    expect(m.html.includes("Decision released."), "meeting: decided");
    expect(m.html.includes("Hike 25 bp"), "meeting: outcome");
    numbersMatch(m.html, doc.final_pre_decision, "meeting (final pre-decision)");
    expect(m.html.includes("SYNTHETIC test file"), "meeting: view rendered");
    expect(m.html.includes("supports the timing of the view; it does not prove it"), "meeting: support wording");
    expect(m.html.includes("Workflow run"), "meeting: workflow run link");
    expect(m.html.includes(doc.view.capture_history[0].sha256.slice(0, 12)), "meeting: view hash");
  },
};

for (const [name, fn] of Object.entries(states)) {
  console.log(`state: ${name}`);
  const before = failures;
  await fn(load(name));
  if (failures === before) console.log("  ok");
}
rmSync(current, { recursive: true, force: true });
console.log(`${checks} checks, ${failures} failed`);
process.exit(failures ? 1 : 0);
