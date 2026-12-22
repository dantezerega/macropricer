import type { Outcome } from "@/lib/schema";
import { fmtCents, fmtCount, fmtPct } from "@/lib/format";
import { Badge } from "@/components/ui/badge-clean";

const FLAG_TEXT: Record<string, string> = {
  one_sided_no_bid: "no bid",
  one_sided_no_ask: "no ask",
  wide: "wide",
  locked: "locked",
  empty: "empty book",
  crossed: "crossed book",
};

function outcomeName(o: Outcome): string {
  if (o.move_bp === 0) return "No change";
  const dir = o.move_bp > 0 ? "Hike" : "Cut";
  return o.open_ended ? `${dir} >25 bp` : `${dir} ${Math.abs(o.move_bp)} bp`;
}

/** Kalshi outcomes, largest move cut to largest hike. Probabilities are
 * normalized bid/ask midpoints; bid/ask and volume are shown beside them. */
export function Distribution({ outcomes, caption }: { outcomes: Outcome[]; caption: string }) {
  const rows = [...outcomes].sort((a, b) => a.move_bp - b.move_bp);
  return (
    <div className="table-wrap">
    <table className="dist">
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th scope="col">Outcome</th>
          <th scope="col" className="r">Probability</th>
          <th scope="col" className="r">Bid / ask</th>
          <th scope="col" className="r">Width</th>
          <th scope="col" className="r">Volume</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((o) => {
          const p = o.probability ?? 0;
          const width = o.bid != null || o.ask != null ? (o.ask ?? 1) - (o.bid ?? 0) : null;
          const flags = o.flags.filter((f) => f !== "ok").map((f) => FLAG_TEXT[f] ?? f);
          return (
            <tr key={o.ticker}>
              <th scope="row" className="dist-name">
                {outcomeName(o)}
              </th>
              <td className="dist-p r">
                <span className="bar" aria-hidden="true">
                  <span className="bar-fill" style={{ width: `${Math.min(100, p * 100)}%` }} />
                </span>
                <span className="num">{fmtPct(o.probability)}</span>
              </td>
              <td className="r num dist-ba">
                {fmtCents(o.bid)} / {fmtCents(o.ask)}
                {flags.length > 0 && <Badge className="badge-gap">{flags.join(", ")}</Badge>}
              </td>
              <td className="r num dist-w">{width == null ? "n/a" : fmtCents(width)}</td>
              <td className="r num dist-v">{fmtCount(o.volume)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
    </div>
  );
}
