// Schema for data/site/latest.json, written by pipeline/macropricer/export.py.
// Only fields the site reads are declared; unknown fields are stripped.
import { z } from "zod";

const iso = z.string().refine((s) => !Number.isNaN(Date.parse(s)), "not an ISO timestamp");
const num = z.number().finite();
const nnum = num.nullable();

export const OutcomeSchema = z.object({
  ticker: z.string(),
  label: z.string(),
  move_bp: z.number().int(),
  open_ended: z.boolean(),
  bid: nnum,
  ask: nnum,
  bid_size: num,
  ask_size: num,
  last: nnum,
  volume: num,
  open_interest: num,
  mid: nnum,
  half_spread: nnum,
  flags: z.array(z.string()),
  probability: nnum,
});

const KalshiSchema = z.object({
  as_of: iso,
  complete: z.boolean(),
  expected_move_bp: nnum,
  raw_sum: nnum,
  issues: z.array(z.string()),
  assumptions: z.array(z.string()),
  outcomes: z.array(OutcomeSchema),
});

const FuturesSchema = z.object({
  method: z.string().nullable(),
  contract: z.string().nullable(),
  as_of: iso.nullable(),
  r_pre: nnum,
  r_post: nnum,
  move_bp: nnum,
  amplification: nnum,
  alternative_move_bp: nnum,
  flags: z.array(z.string()),
  steps: z.array(z.string()),
});

const BandSchema = z.object({
  kalshi_spread_bp: num,
  kalshi_fee_bp: num,
  futures_tick_bp: num,
  total_bp: num,
  notes: z.array(z.string()),
});

const ComparisonSchema = z.object({
  status: z.enum(["ok", "not_comparable", "incomplete"]),
  gap_bp: nnum,
  label: z.enum(["within frictions", "exceeds frictions"]).nullable(),
  seconds_apart: nnum,
  reasons: z.array(z.string()),
  band: BandSchema.nullable(),
});

export const SummarySchema = z.object({
  captured_at: iso,
  rebuilt: z.boolean().optional(),
  kalshi: KalshiSchema,
  futures: FuturesSchema.nullable(),
  comparison: ComparisonSchema.nullable(),
});

export const HistoryPointSchema = z.object({
  t: iso,
  kalshi_move_bp: nnum,
  futures_move_bp: nnum,
  gap_bp: nnum,
  band_bp: nnum,
  label: z.string().nullable(),
  status: z.string().nullable(),
  rebuilt: z.boolean().optional(),
});

const SourceStatusSchema = z.object({
  last_attempt: iso.nullable(),
  last_attempt_ok: z.boolean(),
  last_error: z.string().nullable(),
  as_of: iso.nullable(),
});

export const LatestSchema = z.object({
  synthetic: z.boolean().optional(),
  generated_at: iso,
  code_version: z.string(),
  collection_started: iso.nullable(),
  snapshot_count: z.number().int().nonnegative(),
  sources: z.object({
    kalshi: SourceStatusSchema,
    effr: SourceStatusSchema,
    futures: z.object({ published: z.boolean(), note: z.string().nullable() }),
  }),
  effr: z
    .object({ date: z.string(), effr: num, source: z.string(), target_low: num, target_high: num })
    .nullable(),
  assumptions: z.object({
    open_bucket_extra_bp: num,
    pairing_window_seconds: num,
    kalshi_taker_fee_coef: num,
    kalshi_fee_verified: z.boolean(),
    zq_tick: num,
    zq_tick_verified: z.boolean(),
    late_month_amplification: num,
    stale_after_seconds: z.object({ kalshi: num, futures: num, effr: num }),
  }),
  next_meeting: z
    .object({ decision_date: z.string(), decision_time: iso, event_ticker: z.string() })
    .nullable(),
  upcoming: z.array(
    z.object({
      decision_date: z.string(),
      decision_time: iso,
      event_ticker: z.string(),
      latest: SummarySchema,
      history: z.array(HistoryPointSchema),
    }),
  ),
  meeting_index: z
    .array(z.object({ decision_date: z.string(), decided: z.boolean(), event_ticker: z.string(), has_view: z.boolean() }))
    .optional(),
  repo_url: z.string().optional(),
});

const OutcomeRecordSchema = z.object({
  decision_date: z.string(),
  move_bp: z.number(),
  target_before: z.array(num).optional(),
  target_after: z.array(num).optional(),
  before_fixing_date: z.string().optional(),
  after_fixing_date: z.string().optional(),
  source: z.string().optional(),
  kalshi_settled_move_bp: nnum.optional(),
  recorded_at: iso.optional(),
  flags: z.array(z.string()).optional(),
});

export const MeetingSchema = z.object({
  synthetic: z.boolean().optional(),
  decision_date: z.string(),
  decision_time: iso,
  event_ticker: z.string(),
  kalshi_close_time: iso,
  decided: z.boolean(),
  latest: SummarySchema,
  history: z.array(HistoryPointSchema),
  final_pre_decision: SummarySchema.nullable(),
  outcome: OutcomeRecordSchema.nullable(),
  view: z.object({
    file: z.string(),
    exists: z.boolean(),
    markdown: z.string().nullable(),
    capture_history: z.array(
      z.object({
        first_captured_at: iso,
        sha256: z.string(),
        run_url: z.string().nullable().optional(),
        code_version: z.string().nullable().optional(),
      }),
    ),
    commits: z.array(z.object({ sha: z.string(), committed_at: iso })).optional(),
    first_captured_before_decision: z.boolean(),
  }),
  rules: z
    .object({
      captured_at: iso,
      sha256: z.string().optional(),
      rules: z.array(z.object({ ticker: z.string(), label: z.string(), primary: z.string(), secondary: z.string() })),
    })
    .nullable(),
});

export const TrackRecordSchema = z.object({
  generated_at: iso,
  sample_size: z.number().int().nonnegative(),
  note: z.string(),
  meetings: z.array(
    z.object({
      decision_date: z.string(),
      final_snapshot_at: iso.nullable(),
      kalshi_move_bp: nnum,
      futures_move_bp: nnum,
      actual_move_bp: nnum,
      kalshi_error_bp: nnum,
      futures_error_bp: nnum,
      view_file: z.string().nullable(),
      view_first_captured_before_decision: z.boolean(),
    }),
  ),
});

export type Latest = z.infer<typeof LatestSchema>;
export type Summary = z.infer<typeof SummarySchema>;
export type Outcome = z.infer<typeof OutcomeSchema>;
export type HistoryPoint = z.infer<typeof HistoryPointSchema>;
export type Upcoming = Latest["upcoming"][number];
export type Meeting = z.infer<typeof MeetingSchema>;
export type TrackRecord = z.infer<typeof TrackRecordSchema>;
