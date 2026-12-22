import type { Meeting } from "@/lib/schema";
import { fmtDateTimeET } from "@/lib/format";
import { ViewMarkdown } from "./ViewMarkdown";

/** The owner's paper-trade view for a meeting, with the evidence for when it
 * existed. The evidence supports the timing; it does not prove it. */
export function ViewSection({ meeting, repoUrl }: { meeting: Meeting; repoUrl: string }) {
  const v = meeting.view;
  const decision = Date.parse(meeting.decision_time);
  if (!v.exists || !v.markdown) {
    return (
      <section aria-labelledby="view-title" className="block-section">
        <h2 id="view-title">Paper trade view</h2>
        <p>No view published.</p>
      </section>
    );
  }
  const commits = v.commits ?? [];
  return (
    <section aria-labelledby="view-title" className="block-section">
      <h2 id="view-title">Paper trade view</h2>
      <p className="small">
        <strong>Paper trade only. Not investment advice.</strong> Written by the site owner in{" "}
        <a href={`${repoUrl}/blob/main/${v.file}`}>{v.file}</a>.
      </p>
      <ViewMarkdown markdown={v.markdown} />

      <h3>When this view existed</h3>
      <p className="small muted">
        This evidence supports the timing of the view; it does not prove it. Commit dates can be set by the author.
        Snapshot times come from GitHub Actions runs, which can be delayed but not backdated.
      </p>
      {v.capture_history.length > 0 ? (
        <div className="table-wrap">
          <table className="compact">
            <caption>Versions seen by the snapshot job</caption>
            <thead>
              <tr>
                <th scope="col">First captured (ET)</th>
                <th scope="col">Before the decision?</th>
                <th scope="col">SHA-256</th>
                <th scope="col">Run</th>
              </tr>
            </thead>
            <tbody>
              {v.capture_history.map((h) => (
                <tr key={h.sha256 + h.first_captured_at}>
                  <td className="num">{fmtDateTimeET(h.first_captured_at)}</td>
                  <td>{Date.parse(h.first_captured_at) < decision ? "Yes" : "No, after"}</td>
                  <td>
                    <code title={h.sha256}>{h.sha256.slice(0, 12)}…</code>
                  </td>
                  <td>{h.run_url ? <a href={h.run_url}>Workflow run</a> : <span className="muted">not recorded</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="small">The snapshot job has not captured this file yet.</p>
      )}
      <p className="small">
        Commits:{" "}
        {commits.length ? (
          commits.map((c, i) => (
            <span key={c.sha}>
              {i > 0 && ", "}
              <a href={`${repoUrl}/commit/${c.sha}`}>
                <code>{c.sha.slice(0, 7)}</code>
              </a>{" "}
              <span className="muted">({fmtDateTimeET(c.committed_at)})</span>
            </span>
          ))
        ) : (
          <span className="muted">not available in this export</span>
        )}
        . <a href={`${repoUrl}/commits/main/${v.file}`}>Full file history</a>
      </p>
    </section>
  );
}
