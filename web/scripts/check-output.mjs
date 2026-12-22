// Scans the production build for things that must never ship:
// synthetic preview data, restricted futures quotes and secrets.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

const root = path.resolve(process.argv[2] ?? ".next");

// Privately held futures prices live only in git-ignored files on this machine;
// read them here so the numbers themselves are never written into the repo.
const privateDir = path.resolve("..", "data", "futures_manual");
const privatePrices = [];
if (existsSync(privateDir)) {
  for (const name of readdirSync(privateDir)) {
    if (!name.endsWith(".json") || name === "example.json") continue;
    const text = readFileSync(path.join(privateDir, name), "utf8");
    for (const m of text.matchAll(/"price"\s*:\s*([0-9.]+)/g)) privatePrices.push(m[1]);
  }
}
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const banned = [
  // The synthetic file and its loader must not be in the build at all.
  [/SYNTHETIC-27JAN|"synthetic":\s*true/, "synthetic preview data"],
  [/futures_manual\/(?!example)/, "a reference to a private futures file"],
  [/FRED_API_KEY\s*[=:]\s*["']?[A-Za-z0-9]{8,}/, "a FRED key"],
  [/gh[pousr]_[A-Za-z0-9]{30,}/, "a GitHub token"],
];
for (const price of privatePrices) {
  banned.push([new RegExp(`(?<![0-9.])${esc(price)}(?![0-9])`), "a privately held futures price"]);
}
const skipDirs = new Set(["cache", "dev"]);
let files = 0;
const hits = [];
function walk(dir) {
  for (const name of readdirSync(dir)) {
    const p = path.join(dir, name);
    const st = statSync(p);
    if (st.isDirectory()) {
      if (!skipDirs.has(name)) walk(p);
      continue;
    }
    if (!/\.(js|html|json|rsc|txt|css|map|body|meta)$/.test(name)) continue;
    files += 1;
    const text = readFileSync(p, "utf8");
    for (const [re, what] of banned) if (re.test(text)) hits.push(`${path.relative(root, p)}: ${what}`);
    // The loader must be compiled out (source maps quote the source, so skip them).
    if (!name.endsWith(".map") && /loadSynthetic|synthetic data is available only/.test(text)) hits.push(`${path.relative(root, p)}: synthetic loader`);
    // (The Methodology page's labeled "SYNTHETIC EXAMPLE" is allowed; preview labels are not.)
    if (/\.(html|rsc|body)$/.test(name) && /SYNTHETIC PREVIEW|SYNTHETIC: made-up|>SYNTHETIC<|SYNTHETIC\. Expected move/.test(text)) {
      hits.push(`${path.relative(root, p)}: rendered synthetic-preview label`);
    }
  }
}
walk(root);
if (hits.length) {
  console.error(`check-output: FAILED\n${hits.join("\n")}`);
  process.exit(1);
}
console.log(`check-output: ok (${files} files scanned in ${root}; ${privatePrices.length} private prices checked)`);
