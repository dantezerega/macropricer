import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Countdown } from "@/components/Countdown";
import { Distribution } from "@/components/Distribution";
import { Freshness } from "@/components/Freshness";
import { ComparisonHeadline, KalshiHeadline } from "@/components/Headline";
import { HistoryChart, type Series } from "@/components/HistoryChart";
import { REPO_URL } from "@/components/SiteChrome";
import { ViewSection } from "@/components/ViewSection";
import { comparisonEnabled, loadLatest, loadMeeting } from "@/lib/data";
import { fmtBp, fmtDateTimeET, fmtDecisionDate, fmtShortDate, fmtTimeET } from "@/lib/format";
import { comparisonReadout, kalshiReadout } from "@/lib/readout";
import { Badge } from "@/components/ui/badge-clean";

export const revalidate = 300;
export const dynamicParams = true;

const KALSHI: Series = { key: "kalshi_move_bp", name: "Kalshi", className: "s-kalshi" };
const FUTURES: Series = { key: "futures_move_bp", name: "Futures", className: "s-futures" };

export async function generateStaticParams() {
  const { data } = await loadLatest();
  const dates = data.meeting_index?.map((m) => m.decision_date) ?? data.upcoming.map((u) => u.decision_date);
  return dates.map((date) => ({ date }));
}

type Props = { params: Promise<{ date: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { date } = await params;
  return { title: `FOMC ${date}: macropricer` };
}

function moveName(move: number): string {
  if (move === 0) return "No change";
  return `${move > 0 ? "Hike" : "Cut"} ${Math.abs(move)} bp`;
}

export default async function MeetingPage({ params }: Props) {
  const { date } = await params;
  const [loaded, latest] = await Promise.all([loadMeeting(date), loadLatest()]);
  if (!loaded) notFound();
  const m = loaded.data;
  const synthetic = loaded.origin === "synthetic";
  const full = comparisonEnabled(latest.data);
  const repoUrl = latest.data.repo_url ?? REPO_URL;
  const s = m.decided && m.final_pre_decision ? m.final_pre_decision : m.latest;
  const readout = full ? comparisonReadout(s, m.decision_date) : kalshiReadout(s, m.decision_date);
  const stale = latest.data.assumptions.stale_after_seconds;
  const rules = m.rules;
  const secondary = rules ? [...new Set(rules.rules.map((r) => r.secondary))] : [];

  return (
    <div className="page">
      {synthetic && (
        <p className="synthetic-banner" role="note">
          SYNTHETIC PREVIEW. Every number on this page is made up to show the full-comparison layout. It is not market data.
        </p>
      )}
      <div className="page-head">
        <p className="crumbs">
          <Link href="/">Home</Link> / Meeting
        </p>
        <h1>
          FOMC decision: {fmtDecisionDate(m.decision_date)}, {fmtTimeET(m.decision_time)}
        </h1>
        <p className="muted">
          {m.decided ? "Decision released." : <Countdown decisionTime={m.decision_time} />} Kalshi event{" "}
          <code>{m.event_ticker}</code>, trading closes {fmtDateTimeET(m.kalshi_close_time)}.
        </p>
      </div>

      {m.decided && (
        <section aria-labelledby="outcome-title" className="block-section">
          <h2 id="outcome-title">Outcome</h2>
          {m.outcome ? (
            <p>
              <strong>{moveName(m.outcome.move_bp)}</strong>
              {m.outcome.target_before && m.outcome.target_after && (
                <>
                  {" "}(target range {m.outcome.target_before.map((x) => `${x.toFixed(2)}%`).join(" to ")} before,{" "}
                  {m.outcome.target_after.map((x) => `${x.toFixed(2)}%`).join(" to ")} after)
                </>
              )}
              . <span className="muted">Source: {m.outcome.source ?? "NY Fed"}.</span>
              {m.outcome.flags && m.outcome.flags.length > 0 && (
                <Badge tone="warning" className="badge-gap">{m.outcome.flags.join(", ").replaceAll("_", " ")}</Badge>
              )}
            </p>
          ) : (
            <p>Outcome not recorded yet. It is recorded once the NY Fed publishes the first fixing after the decision.</p>
          )}
          <p className="small muted">
            {m.final_pre_decision
              ? `The figures below are from the last snapshot captured before the decision or Kalshi's close, whichever came first: ${fmtDateTimeET(m.final_pre_decision.captured_at)}.`
              : "No snapshot was captured before the decision."}
          </p>
        </section>
      )}

      <div className="two-col block-section wide">
        <div className="headline-col" style={{ display: "grid", gap: "1rem" }}>
          <h2 className="sr-only">{m.decided ? "Final pre-decision pricing" : "Latest pricing"}</h2>
          {full ? (
            <ComparisonHeadline s={s} data={latest.data} decisionDate={m.decision_date} synthetic={synthetic} />
          ) : (
            <KalshiHeadline s={s} decisionDate={m.decision_date} />
          )}
          <p className="readout">{readout}</p>
          {s.kalshi.outcomes.length > 0 && (
            <Distribution outcomes={s.kalshi.outcomes} caption={`Kalshi outcome probabilities (${m.event_ticker})`} />
          )}
          <p className="small muted">
            Probabilities are bid/ask midpoints normalized to 100% (raw sum{" "}
            <span className="num">{s.kalshi.raw_sum != null ? `${(s.kalshi.raw_sum * 100).toFixed(1)}%` : "n/a"}</span>).
            Prices in cents per $1 contract.
          </p>
          {!s.kalshi.complete && s.kalshi.issues.length > 0 && (
            <p className="small">
              <strong>Why no expected move:</strong> {s.kalshi.issues.join("; ").replaceAll("_", " ")}
            </p>
          )}
        </div>
        <aside aria-label="Data for this meeting">
          <dl className="facts">
            <div>
              <dt>{m.decided ? "Snapshot shown" : "Kalshi quotes"}</dt>
              <dd>
                <span className="num">{fmtDateTimeET(s.kalshi.as_of)}</span>{" "}
                {!m.decided && <Freshness asOf={s.kalshi.as_of} maxAgeSeconds={stale.kalshi} />}
              </dd>
            </div>
            {full && s.futures && (
              <div>
                <dt>Futures leg</dt>
                <dd>
                  {s.futures.move_bp != null ? (
                    <>
                      <span className="num">{fmtBp(s.futures.move_bp)}</span> from {s.futures.contract} (
                      {s.futures.method === "next_month" ? "next-month contract" : "same-month contract"}), quote{" "}
                      {s.futures.as_of ? fmtDateTimeET(s.futures.as_of) : "n/a"}. One futures tick is{" "}
                      {latest.data.assumptions.zq_tick}
                      {!latest.data.assumptions.zq_tick_verified && <strong className="caveat"> (tick size unverified)</strong>}.
                    </>
                  ) : (
                    <>Not computed: {s.futures.flags.join(", ").replaceAll("_", " ") || "no quote"}.</>
                  )}
                </dd>
              </div>
            )}
            <div>
              <dt>Snapshots</dt>
              <dd>
                <span className="num">{m.history.length}</span> since{" "}
                {m.history[0] ? fmtDateTimeET(m.history[0].t) : "n/a"}
              </dd>
            </div>
          </dl>
        </aside>
      </div>

      <section className="history" aria-labelledby="history-title">
        <h2 id="history-title">Expected move for {fmtShortDate(m.decision_date)} since collection began</h2>
        {full && (
          <p className="legend">
            <span className="key s-kalshi">Kalshi (solid)</span>
            <span className="key s-futures">Futures (dashed)</span>
          </p>
        )}
        {m.history.length >= 2 ? (
          <HistoryChart
            points={m.history}
            series={full ? [KALSHI, FUTURES] : [KALSHI]}
            showGap={full}
            title={`${synthetic ? "SYNTHETIC. " : ""}Expected move for the ${m.decision_date} decision at each snapshot, in basis points`}
            watermark={synthetic ? "SYNTHETIC" : undefined}
          />
        ) : (
          <p className="muted">One snapshot so far. The chart appears after the second.</p>
        )}
        <p className="small muted">
          Breaks in the line and hatched areas mark gaps in collection; nothing is drawn across missing data.
        </p>
      </section>

      <ViewSection meeting={m} repoUrl={repoUrl} />

      {rules && (
        <section aria-labelledby="rules-title" className="block-section">
          <h2 id="rules-title">Contract rules</h2>
          <p className="small muted">
            As published by Kalshi, captured {fmtDateTimeET(rules.captured_at)}. A change in the rules text is
            recorded as a new version.
          </p>
          <details>
            <summary>Rules for each outcome</summary>
            <ul className="small">
              {rules.rules.map((r) => (
                <li key={r.ticker}>
                  <strong>{r.label}:</strong> {r.primary}
                </li>
              ))}
            </ul>
            {secondary.map((t, i) => (
              <p key={i} className="rules-text">{t}</p>
            ))}
          </details>
        </section>
      )}
    </div>
  );
}
