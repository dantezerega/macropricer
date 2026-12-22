import type { Metadata } from "next";
import Link from "next/link";
import { EmptyState } from "@/components/ui/empty-state-clean";
import { comparisonEnabled, loadLatest, loadTrackRecord } from "@/lib/data";
import { fmtBp, fmtDateTimeET, fmtDecisionDate, fmtShortDate } from "@/lib/format";

export const revalidate = 300;
export const metadata: Metadata = { title: "Track record: macropricer" };

export default async function TrackRecordPage() {
  const [{ data: tr, origin }, { data: latest }] = await Promise.all([loadTrackRecord(), loadLatest()]);
  const full = comparisonEnabled(latest);
  const started = latest.collection_started;
  const next = latest.next_meeting;
  const rows = [...tr.meetings].sort((a, b) => b.decision_date.localeCompare(a.decision_date));

  return (
    <div className="page">
      {origin === "synthetic" && (
        <p className="synthetic-banner" role="note">
          SYNTHETIC PREVIEW. Every number on this page is made up. It is not market data.
        </p>
      )}
      <div className="page-head">
        <h1>Track record</h1>
        <p>
          What each market priced in the last snapshot captured before the decision, against what the Fed did.
          Sample size: <strong className="num">{tr.sample_size}</strong>{" "}
          {tr.sample_size === 1 ? "meeting" : "meetings"}.
        </p>
      </div>

      {rows.length === 0 ? (
        <EmptyState
          icon={null}
          title="No FOMC decision has passed since collection began"
          text={
            <>
              Collection began {started ? fmtDateTimeET(started) : "recently"}.{" "}
              {next ? (
                <>
                  The first entry will be the{" "}
                  <Link href={`/meetings/${next.decision_date}`}>{fmtDecisionDate(next.decision_date)}</Link> decision.{" "}
                </>
              ) : null}
              Earlier meetings are not shown: no pre-decision snapshots were captured for them, and none are rebuilt.
            </>
          }
        />
      ) : (
        <div className="table-wrap">
          <table>
            <caption>Final pre-decision snapshot vs outcome</caption>
            <thead>
              <tr>
                <th scope="col">Decision</th>
                <th scope="col">Final snapshot (ET)</th>
                <th scope="col" className="r">Kalshi</th>
                {full && <th scope="col" className="r">Futures</th>}
                <th scope="col" className="r">Actual</th>
                <th scope="col" className="r">Kalshi minus actual</th>
                {full && <th scope="col" className="r">Futures minus actual</th>}
                <th scope="col">View</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.decision_date}>
                  <th scope="row">
                    <Link href={`/meetings/${r.decision_date}`}>{fmtShortDate(r.decision_date)}, {r.decision_date.slice(0, 4)}</Link>
                  </th>
                  <td className="num">{r.final_snapshot_at ? fmtDateTimeET(r.final_snapshot_at) : "none captured"}</td>
                  <td className="r num">{fmtBp(r.kalshi_move_bp)}</td>
                  {full && <td className="r num">{fmtBp(r.futures_move_bp)}</td>}
                  <td className="r num">{r.actual_move_bp == null ? "not recorded" : fmtBp(r.actual_move_bp, 0)}</td>
                  <td className="r num">{fmtBp(r.kalshi_error_bp)}</td>
                  {full && <td className="r num">{fmtBp(r.futures_error_bp)}</td>}
                  <td>
                    {r.view_file ? (
                      <Link href={`/meetings/${r.decision_date}#view-title`}>
                        Paper view{r.view_first_captured_before_decision ? "" : " (captured after decision)"}
                      </Link>
                    ) : (
                      <span className="muted">No view published</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <section className="block-section">
        <h2>How entries are chosen</h2>
        <ul>
          <li>
            Only snapshots captured live by the collection job are used. Each entry uses the last one taken before the
            2:00 p.m. ET decision or Kalshi&apos;s close, whichever is earlier.
          </li>
          <li>Nothing before collection began is shown, and no missing snapshot is rebuilt or filled in.</li>
          <li>
            The actual move comes from the federal funds target range published by the NY Fed before and after the
            decision.
          </li>
          <li>{tr.note}</li>
        </ul>
      </section>
    </div>
  );
}
