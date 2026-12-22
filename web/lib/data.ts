// Loads the exported site data.
//
// Production: fetched server-side from the public GitHub repo with timed
// revalidation (REVALIDATE_SECONDS). If a fetch or schema check fails during
// revalidation we throw, and Next.js keeps serving the last page it generated
// successfully ("the last successfully generated data will continue to be
// served from the cache"), with that data's original timestamps. During the
// build, a failed fetch falls back to the copy of data/site in the repo.
//
// Development only: SYNTHETIC_PREVIEW=1 loads clearly labeled synthetic data,
// and DATA_DIR=<folder> reads a local export (for testing states). Neither
// path exists in a production build: process.env.NODE_ENV is replaced at build
// time, so both branches are removed.
import { readFile } from "node:fs/promises";
import path from "node:path";
import { LatestSchema, type Latest } from "./schema";

export const REVALIDATE_SECONDS = 300;
const DEFAULT_BASE = "https://raw.githubusercontent.com/dantezerega/macropricer/main/data/site";

export type Loaded = {
  data: Latest;
  origin: "remote" | "repo-copy" | "local-dir" | "synthetic";
};

function validate(raw: unknown, where: string): Latest {
  const parsed = LatestSchema.safeParse(raw);
  if (!parsed.success) {
    throw new Error(`site data from ${where} failed validation: ${parsed.error.issues[0]?.message}`);
  }
  return parsed.data;
}

async function readLocal(dir: string): Promise<Latest> {
  const file = path.join(dir, "latest.json");
  return validate(JSON.parse(await readFile(file, "utf8")), file);
}

export async function loadLatest(): Promise<Loaded> {
  if (process.env.NODE_ENV === "development") {
    if (process.env.SYNTHETIC_PREVIEW === "1") {
      const { loadSynthetic } = await import("./synthetic");
      return { data: validate(loadSynthetic(), "synthetic preview"), origin: "synthetic" };
    }
    if (process.env.DATA_DIR) {
      return { data: await readLocal(process.env.DATA_DIR), origin: "local-dir" };
    }
  }

  const base = process.env.DATA_BASE_URL ?? DEFAULT_BASE;
  try {
    const res = await fetch(`${base}/latest.json`, { next: { revalidate: REVALIDATE_SECONDS } });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = validate(await res.json(), base);
    if (data.synthetic) throw new Error("refusing synthetic data outside the synthetic preview");
    return { data, origin: "remote" };
  } catch (err) {
    const building = process.env.NEXT_PHASE === "phase-production-build";
    if (building || process.env.NODE_ENV === "development") {
      const data = await readLocal(path.join(process.cwd(), "..", "data", "site"));
      if (data.synthetic) throw new Error("refusing synthetic data in the repo copy");
      return { data, origin: "repo-copy" };
    }
    throw err;
  }
}

// One flag switches between the Kalshi-only state and the full comparison.
// It defaults to off. The comparison also needs futures to be published in
// the data itself, so turning the flag on early shows nothing it shouldn't.
export function comparisonEnabled(data: Latest): boolean {
  if (process.env.FUTURES_COMPARISON !== "on") return false;
  if (data.synthetic) return true;
  return data.sources.futures.published;
}
