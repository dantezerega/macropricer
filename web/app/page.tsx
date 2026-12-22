import Link from "next/link";
import { Countdown } from "@/components/Countdown";
import { Distribution } from "@/components/Distribution";
import { Freshness } from "@/components/Freshness";
import { ComparisonHeadline, KalshiHeadline } from "@/components/Headline";
import { HistoryChart, type Series } from "@/components/HistoryChart";
import { LaterMeetings } from "@/components/LaterMeetings";
import { MoveChanges } from "@/components/MoveChanges";
import { comparisonEnabled, loadLatest } from "@/lib/data";
import { fmtDateTimeET, fmtDecisionDate, fmtRate, fmtTimeET } from "@/lib/format";
import { comparisonReadout, kalshiReadout } from "@/lib/readout";

export const revalidate = 300;

const KALSHI: Series = { key: "kalshi_move_bp", name: "Kalshi", className: "s-kalshi" };
const FUTURES: Series = { key: "futures_move_bp", name: "Futures", className: "s-futures" };

export default async function Home() {
  const { data, origin } = await loadLatest();
  const full = comparisonEnabled(data);
  const next = data.upcoming[0];
  const synthetic = origin === "synthetic";

  if (!next) {
    return (
      <div className="page">
        <h1 className="ts-title">No upcoming FOMC decision in the data yet</h1>
        <p>Snapshots appear here after the first successful collection run.</p>
      </div>
    );
  }

  const s = next.latest;
  const kStatus = data.sources.kalshi;
  const stale = data.assumptions.stale_after_seconds;
  const readout = full ? comparisonReadout(s, next.decision_date) : kalshiReadout(s, next.decision_date);
  const first = next.history[0]?.t ?? null;

  return (
    <div className="page">
      {synthetic && (
        <p className="synthetic-banner" role="note">
          SYNTHETIC PREVIEW. Every number on this page is made up to show the full-comparison layout. It is not market data.
        </p>
      )}
      <section className="ts-spotlight" aria-labelledby="decision">
        <h1 id="decision" className="title">
          Next FOMC decision: {fmtDecisionDate(next.decision_date)}, {fmtTimeET(next.decision_time)}
        </h1>
        <p className="scope">
          <Countdown decisionTime={next.decision_time} />
        </p>

        <div className="work">
          {full ? (
            <ComparisonHeadline s={s} data={data} decisionDate={next.decision_date} synthetic={synthetic} />
          ) : (
            <KalshiHeadline s={s} decisionDate={next.decision_date} />
          )}
          <p className="readout">
            {readout} <Link href={`/meetings/${next.decision_date}`}>Meeting detail</Link>
          </p>
          {s.kalshi.outcomes.length > 0 && (
            <Distribution
              outcomes={s.kalshi.outcomes}
              caption={`Kalshi outcome probabilities (${next.event_ticker})`}
            />
          )}
          <p className="small muted">
            Probabilities are bid/ask midpoints normalized to 100%. The raw midpoints summed to{" "}
            <span className="num">{s.kalshi.raw_sum != null ? `${(s.kalshi.raw_sum * 100).toFixed(1)}%` : "n/a"}</span>.
            {" "}Open-ended buckets are valued at ±{25 + data.assumptions.open_bucket_extra_bp} bp. Prices in cents per $1 contract.
          </p>
        </div>

        <aside className="detail" aria-label="Data and later meetings">
          <dl className="facts">
            <div>
              <dt>Kalshi quotes</dt>
              <dd>
                <span className="num">{fmtDateTimeET(s.kalshi.as_of)}</span>{" "}
                <Freshness asOf={kStatus.as_of} maxAgeSeconds={stale.kalshi} />
                {!kStatus.last_attempt_ok && kStatus.last_attempt && (
                  <span className="block warn-text">
                    Latest fetch failed at {fmtDateTimeET(kStatus.last_attempt)}; showing the last good quotes.
                  </span>
                )}
              </dd>
            </div>
            {data.effr && (
              <div>
                <dt>EFFR</dt>
                <dd>
                  <span className="num">{fmtRate(data.effr.effr)}</span> on {data.effr.date}, target range{" "}
                  <span className="num">{fmtRate(data.effr.target_low)}</span> to{" "}
                  <span className="num">{fmtRate(data.effr.target_high)}</span>{" "}
                  ({data.effr.source})
                </dd>
              </div>
            )}
            {full && s.futures?.as_of && (
              <div>
                <dt>Futures quote</dt>
                <dd>
                  <span className="num">{fmtDateTimeET(s.futures.as_of)}</span> ({s.futures.contract},{" "}
                  {s.futures.method === "next_month" ? "next-month contract" : "same-month contract"})
                </dd>
              </div>
            )}
            <div>
              <dt>Collection</dt>
              <dd>
                <span className="num">{next.history.length}</span> snapshots since{" "}
                {first ? fmtDateTimeET(first) : "n/a"}. Earlier history is not shown because it was not collected.
              </dd>
            </div>
          </dl>
          <MoveChanges upcoming={data.upcoming} />
          <LaterMeetings meetings={data.upcoming.slice(1)} showFutures={full} />
        </aside>
      </section>

      <section className="history" aria-labelledby="history-title">
        <h2 id="history-title">Expected move since collection began</h2>
        {full && (
          <p className="legend">
            <span className="key s-kalshi">Kalshi (solid)</span>
            <span className="key s-futures">Futures (dashed)</span>
          </p>
        )}
        {next.history.length >= 2 ? (
          <HistoryChart
            points={next.history}
            series={full ? [KALSHI, FUTURES] : [KALSHI]}
            title={`${synthetic ? "SYNTHETIC. " : ""}Expected move for the ${next.decision_date} decision at each snapshot, in basis points`}
            watermark={synthetic ? "SYNTHETIC" : undefined}
          />
        ) : (
          <p className="muted">One snapshot so far. The chart appears after the second.</p>
        )}
        <p className="small muted">
          Breaks in the line and hatched areas mark gaps in collection; nothing is drawn across missing data.
        </p>
      </section>
    </div>
  );
}
