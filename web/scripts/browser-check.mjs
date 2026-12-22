// Browser checks in headless Chrome/Edge over the DevTools protocol:
// console errors, horizontal overflow at 375 px, light and dark mode,
// keyboard order and visible focus, and (with --expect-stale) the view-time
// "Stale" label.
//
//   node scripts/browser-check.mjs http://localhost:3000 [--expect-stale] [--pages /,/methodology]
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

const args = process.argv.slice(2);
const base = args.find((a) => a.startsWith("http")) ?? "http://localhost:3000";
const expectStale = args.includes("--expect-stale");
const pagesArg = args.includes("--pages") ? args[args.indexOf("--pages") + 1] : undefined;
const browserPaths = [
  process.env.BROWSER,
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
].filter(Boolean);
const exe = browserPaths.find((p) => existsSync(p));
if (!exe) throw new Error("no Chrome/Edge found; set BROWSER");

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = mkdtempSync(path.join(tmpdir(), "mp-browser-"));
const port = 9300 + Math.floor(Math.random() * 500);
const proc = spawn(exe, [
  "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
  "--no-first-run", "--no-default-browser-check", "--disable-extensions", "about:blank",
], { stdio: "ignore" });

let ws;
let id = 0;
const pending = new Map();
const events = [];
async function connect() {
  for (let i = 0; i < 50; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      const page = list.find((t) => t.type === "page");
      if (page) {
        ws = new WebSocket(page.webSocketDebuggerUrl);
        await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
        ws.onmessage = (m) => {
          const msg = JSON.parse(m.data);
          if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
          else if (msg.method) events.push(msg);
        };
        return;
      }
    } catch {}
    await sleep(200);
  }
  throw new Error("could not connect to the browser");
}
function send(method, params = {}) {
  return new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
}
async function evaluate(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  return r.result?.result?.value;
}
async function key(k) {
  const code = k === "Tab" ? 9 : 13;
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: k, code: k, windowsVirtualKeyCode: code });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: k, code: k, windowsVirtualKeyCode: code });
}

let failures = 0;
let checks = 0;
const expect = (cond, msg) => { checks += 1; if (!cond) { failures += 1; console.error(`  FAIL ${msg}`); } };

try {
  await connect();
  await send("Runtime.enable");
  await send("Log.enable");
  await send("Page.enable");

  // Pages may be given without a leading slash (Git Bash rewrites "/x" arguments into paths).
  let pages = pagesArg && !pagesArg.startsWith("--") ? pagesArg.split(",").map((p) => (p === "home" ? "/" : "/" + p.replace(/^\/+/, ""))) : null;
  if (!pages) {
    const home = await (await fetch(base + "/")).text();
    const m = home.match(/href="(\/meetings\/\d{4}-\d{2}-\d{2})"/);
    pages = ["/", ...(m ? [m[1]] : []), "/track-record", "/methodology"];
  }

  for (const scheme of ["light", "dark"]) {
    for (const width of [375, 1280]) {
      await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: scheme }] });
      await send("Emulation.setDeviceMetricsOverride", { width, height: 800, deviceScaleFactor: 1, mobile: width < 600 });
      for (const p of pages) {
        const where = `${p} @${width}px ${scheme}`;
        events.length = 0;
        await send("Page.navigate", { url: base + p });
        await sleep(2500);
        const errors = events.filter((e) =>
          e.method === "Runtime.exceptionThrown" ||
          (e.method === "Runtime.consoleAPICalled" && e.params.type === "error") ||
          (e.method === "Log.entryAdded" && e.params.entry.level === "error" && !/favicon/.test(e.params.entry.url ?? "")));
        expect(errors.length === 0, `${where}: console errors: ${errors.map((e) => JSON.stringify(e.params).slice(0, 200)).join(" | ")}`);
        const overflow = await evaluate("document.documentElement.scrollWidth - window.innerWidth");
        expect(overflow <= 1, `${where}: page is ${overflow}px wider than the viewport`);
        const bg = await evaluate("getComputedStyle(document.body).backgroundColor");
        expect(scheme === "dark" ? bg === "rgb(15, 17, 20)" : bg === "rgb(255, 255, 255)", `${where}: ${scheme} background (got ${bg})`);
        if (width === 375 && scheme === "light") {
          // Keyboard: skip link first, then the header; focus must be visible.
          await evaluate("document.activeElement && document.activeElement.blur(); window.scrollTo(0,0)");
          const seen = [];
          for (let i = 0; i < 5; i++) {
            await key("Tab");
            seen.push(await evaluate(`(() => { const a = document.activeElement; const s = getComputedStyle(a);
              return { tag: a.tagName, cls: a.className, text: (a.textContent||'').trim().slice(0,30), outline: s.outlineStyle + ' ' + s.outlineWidth }; })()`));
          }
          expect(seen[0]?.cls === "skip", `${where}: first Tab reaches the skip link (got ${JSON.stringify(seen[0])})`);
          expect(seen.every((f) => f.outline && !f.outline.startsWith("none")), `${where}: focus outline visible on ${JSON.stringify(seen.filter((f) => f.outline.startsWith("none")))}`);
          const texts = seen.map((f) => f.text);
          expect(texts.includes("Track record") && texts.includes("Methodology"), `${where}: header links in tab order (${texts.join(" > ")})`);
        }
        if (expectStale && p === "/") {
          const stale = await evaluate("[...document.querySelectorAll('.facts .tag-warn')].map(e => e.textContent).join(',')");
          expect(/Stale/.test(stale ?? ""), `${where}: Stale label shown (got "${stale}")`);
        }
      }
    }
  }
} finally {
  try { ws?.close(); } catch {}
  proc.kill();
  await sleep(300);
  try { rmSync(profile, { recursive: true, force: true }); } catch {}
}
console.log(`${checks} browser checks, ${failures} failed`);
process.exit(failures ? 1 : 0);
