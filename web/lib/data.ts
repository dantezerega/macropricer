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
import type { z } from "zod";
import { LatestSchema, MeetingSchema, TrackRecordSchema, type Latest, type Meeting, type TrackRecord } from "./schema";

export const REVALIDATE_SECONDS = 300;
const DEFAULT_BASE = "https://raw.githubusercontent.com/dantezerega/macropricer/main/data/site";

export type Origin = "remote" | "repo-copy" | "local-dir" | "synthetic";
export type Loaded<T> = { data: T; origin: Origin };

function validate<S extends z.ZodTypeAny>(schema: S, raw: unknown, where: string): z.infer<S> {
  const parsed = schema.safeParse(raw);
  if (!parsed.success) {
    const i = parsed.error.issues[0];
    throw new Error(`site data from ${where} failed validation at ${i?.path.join(".")}: ${i?.message}`);
  }
  return parsed.data;
}

function refuseSynthetic(raw: unknown, where: string) {
  if (raw && typeof raw === "object" && (raw as { synthetic?: unknown }).synthetic) {
    throw new Error(`refusing synthetic data from ${where}`);
  }
}

/** rel is a path under data/site, e.g. "latest.json" or "meetings/2027-01-27.json". */
async function load<S extends z.ZodTypeAny>(
  schema: S,
  rel: string,
  pickSynthetic: (bundle: SyntheticBundle) => unknown,
): Promise<Loaded<z.infer<S>> | null> {
  if (process.env.NODE_ENV === "development") {
    if (process.env.SYNTHETIC_PREVIEW === "1") {
      const { loadSynthetic } = await import("./synthetic");
      const raw = pickSynthetic(loadSynthetic() as SyntheticBundle);
      if (raw == null) return null;
      return { data: validate(schema, raw, "synthetic preview"), origin: "synthetic" };
    }
    if (process.env.DATA_DIR) {
      const text = await readFile(path.join(process.env.DATA_DIR, rel), "utf8").catch(() => null);
      return text == null ? null : { data: validate(schema, JSON.parse(text), rel), origin: "local-dir" };
    }
  }

  const base = process.env.DATA_BASE_URL ?? DEFAULT_BASE;
  try {
    const res = await fetch(`${base}/${rel}`, { next: { revalidate: REVALIDATE_SECONDS } });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`HTTP ${res.status} for ${rel}`);
    const raw = await res.json();
    refuseSynthetic(raw, base);
    return { data: validate(schema, raw, `${base}/${rel}`), origin: "remote" };
  } catch (err) {
    const building = process.env.NEXT_PHASE === "phase-production-build";
    if (building || process.env.NODE_ENV === "development") {
      const file = path.join(process.cwd(), "..", "data", "site", rel);
      const text = await readFile(file, "utf8").catch(() => null);
      if (text == null) return null;
      const raw = JSON.parse(text);
      refuseSynthetic(raw, file);
      return { data: validate(schema, raw, file), origin: "repo-copy" };
    }
    throw err;
  }
}

type SyntheticBundle = { latest: unknown; meetings: Record<string, unknown>; track_record: unknown };

export async function loadLatest(): Promise<Loaded<Latest>> {
  const r = await load(LatestSchema, "latest.json", (b) => b.latest);
  if (!r) throw new Error("latest.json not found");
  return r;
}

export function isMeetingDate(s: string): boolean {
  return /^\d{4}-\d{2}-\d{2}$/.test(s);
}

export async function loadMeeting(date: string): Promise<Loaded<Meeting> | null> {
  if (!isMeetingDate(date)) return null;
  return load(MeetingSchema, `meetings/${date}.json`, (b) => b.meetings[date] ?? null);
}

export async function loadTrackRecord(): Promise<Loaded<TrackRecord>> {
  const r = await load(TrackRecordSchema, "track_record.json", (b) => b.track_record);
  if (!r) throw new Error("track_record.json not found");
  return r;
}

// One flag switches between the Kalshi-only state and the full comparison.
// It defaults to off. The comparison also needs futures to be published in
// the data itself, so turning the flag on early shows nothing it shouldn't.
export function comparisonEnabled(data: Latest): boolean {
  if (process.env.FUTURES_COMPARISON !== "on") return false;
  if (data.synthetic) return true;
  return data.sources.futures.published;
}
