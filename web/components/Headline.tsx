import Link from "next/link";
import type { Latest, Summary } from "@/lib/schema";
import { fmtBp, fmtBpAbs, fmtShortDate } from "@/lib/format";
import { Badge } from "@/components/ui/badge-clean";

/** State A: Kalshi only. */
export function KalshiHeadline({ s, decisionDate }: { s: Summary; decisionDate: string }) {
  const k = s.kalshi;
  return (
    <div className="headline">
      <p className="figure">
        <span className="figure-value num">{k.complete ? fmtBp(k.expected_move_bp) : "n/a"}</span>
        <span className="figure-label">
          Kalshi expected move for {fmtShortDate(decisionDate)}
          <span className="muted"> (probability-weighted, from bid/ask midpoints)</span>
        </span>
      </p>
      <p className="pending">
        Futures comparison pending data licensing.{" "}
        <Link href="/methodology#futures">Why</Link>
      </p>
    </div>
  );
}

/** State B: full comparison. */
export function ComparisonHeadline({
  s, data, decisionDate, synthetic = false,
}: { s: Summary; data: Latest; decisionDate: string; synthetic?: boolean }) {
  const k = s.kalshi;
  const f = s.futures;
  const c = s.comparison;
  const ok = c?.status === "ok";
  return (
    <div className="headline">
      {synthetic && <p className="synthetic-tag">SYNTHETIC: made-up numbers</p>}
      <dl className="figures">
        <div>
          <dt>Kalshi</dt>
          <dd className="num">{fmtBp(k.expected_move_bp)}</dd>
        </div>
        <div>
          <dt>Futures</dt>
          <dd className="num">{fmtBp(f?.move_bp)}</dd>
        </div>
        <div>
          <dt>Gap</dt>
          <dd className="num">{fmtBp(c?.gap_bp)}</dd>
        </div>
        <div>
          <dt>Friction band</dt>
          <dd className="num">{c?.band ? `\u00b1${fmtBpAbs(c.band.total_bp)}` : "n/a"}</dd>
        </div>
      </dl>
      <p className="verdict">
        {ok && c?.label ? (
          <Badge size="md" tone={c.label === "within frictions" ? "neutral" : "info"}>
            {c.label === "within frictions" ? "Within frictions" : "Exceeds frictions"}
          </Badge>
        ) : (
          <Badge size="md" tone="warning">{c?.status === "not_comparable" ? "Not comparable" : "Incomplete"}</Badge>
        )}{" "}
        <span className="muted">
          Expected moves for {fmtShortDate(decisionDate)}. Gap = Kalshi minus futures.
        </span>
      </p>
      {c?.band && (
        <p className="small muted">
          Band = Kalshi spread {fmtBpAbs(c.band.kalshi_spread_bp, 2)} + Kalshi fee {fmtBpAbs(c.band.kalshi_fee_bp, 2)}
          {!data.assumptions.kalshi_fee_verified && <strong className="caveat"> (fee rate unverified)</strong>} + one
          futures tick {fmtBpAbs(c.band.futures_tick_bp, 2)}
          {!data.assumptions.zq_tick_verified && <strong className="caveat"> (tick size unverified)</strong>}.{" "}
          <Link href="/methodology#friction">How it is calculated</Link>
        </p>
      )}
    </div>
  );
}
