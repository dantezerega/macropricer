import Link from "next/link";
import type { Upcoming } from "@/lib/schema";
import { fmtBp, fmtPct, fmtShortDate } from "@/lib/format";

export function LaterMeetings({ meetings, showFutures }: { meetings: Upcoming[]; showFutures: boolean }) {
  if (!meetings.length) return null;
  return (
    <div className="table-wrap">
    <table className="compact">
      <caption>Later meetings</caption>
      <thead>
        <tr>
          <th scope="col">Decision</th>
          <th scope="col" className="r">Kalshi</th>
          {showFutures && <th scope="col" className="r">Futures</th>}
          <th scope="col" className="r">P(no change)</th>
        </tr>
      </thead>
      <tbody>
        {meetings.map((m) => {
          const k = m.latest.kalshi;
          const hold = k.outcomes.find((o) => o.move_bp === 0)?.probability ?? null;
          return (
            <tr key={m.decision_date}>
              <th scope="row"><Link href={`/meetings/${m.decision_date}`}>{fmtShortDate(m.decision_date)}</Link></th>
              <td className="r num">{k.complete ? fmtBp(k.expected_move_bp) : "n/a"}</td>
              {showFutures && <td className="r num">{fmtBp(m.latest.futures?.move_bp)}</td>}
              <td className="r num">{fmtPct(hold, 0)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
    </div>
  );
}
