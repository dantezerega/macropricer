"use client";
import { useEffect, useRef, useState } from "react";
import type { HistoryPoint } from "@/lib/schema";
import { niceRange, segments, type Pt } from "@/lib/series";
import { fmtBp, fmtBpAbs, fmtDateTimeET } from "@/lib/format";
import { Badge } from "@/components/ui/badge-clean";

const H = 236;
const M = { l: 52, r: 14, t: 14, b: 40 };

const etFmt = (opts: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", ...opts });
const dayFmt = etFmt({ month: "short", day: "numeric" });
const hourFmt = etFmt({ hour: "numeric" });

function timeTicks(t0: number, t1: number, width: number): { t: number; label: string }[] {
  const span = t1 - t0;
  const maxTicks = Math.max(2, Math.floor(width / 90));
  const hour = 3600_000;
  const steps = [1, 2, 3, 6, 12, 24, 48, 72, 168].map((h) => h * hour);
  const step = steps.find((s) => span / s <= maxTicks) ?? 168 * hour;
  const out: { t: number; label: string }[] = [];
  // Anchor ticks on whole hours UTC; labels are New York time.
  let t = Math.ceil(t0 / step) * step;
  for (; t <= t1; t += step) {
    out.push({ t, label: step >= 24 * hour ? dayFmt.format(t) : hourFmt.format(t).replace(" AM", " a.m.").replace(" PM", " p.m.") });
  }
  return out;
}

export type Series = { key: "kalshi_move_bp" | "futures_move_bp"; name: string; className: string };

export function HistoryChart({
  points, series, title, watermark, showGap = false,
}: { points: HistoryPoint[]; series: Series[]; title: string; watermark?: string; showGap?: boolean }) {
  const rebuiltCount = points.filter((p) => p.rebuilt).length;
  const wrap = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(720);
  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(200, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const built = series.map((s) => ({ ...s, ...segments(points, s.key) }));
  const all = built.flatMap((s) => s.segments.flat());
  const ts = points.map((p) => Date.parse(p.t));
  const t0 = Math.min(...ts);
  const t1 = Math.max(...ts);
  const tSpan = Math.max(t1 - t0, 3600_000);
  const [y0, y1] = niceRange(all.map((p) => p.v), 5, 10);
  const yStep = y1 - y0 > 40 ? 10 : 5;

  const iw = w - M.l - M.r;
  const ih = H - M.t - M.b;
  const x = (t: number) => M.l + ((t - t0) / tSpan) * iw;
  const y = (v: number) => M.t + (1 - (v - y0) / (y1 - y0)) * ih;
  const path = (seg: Pt[]) => seg.map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`).join("");
  const gaps = built[0]?.gaps ?? [];
  const yTicks: number[] = [];
  for (let v = y0; v <= y1 + 1e-9; v += yStep) yTicks.push(v);

  return (
    <div ref={wrap} className="chart">
      <svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={title} className="chart-svg">
        <defs>
          <pattern id="gap-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="6" className="hatch" />
          </pattern>
        </defs>
        {yTicks.map((v) => (
          <g key={v}>
            <line x1={M.l} x2={w - M.r} y1={y(v)} y2={y(v)} className={v === 0 ? "axis-zero" : "grid"} />
            <text x={M.l - 6} y={y(v)} className="tick" textAnchor="end" dominantBaseline="middle">
              {v > 0 ? `+${v}` : v < 0 ? `\u2212${-v}` : "0"}
            </text>
          </g>
        ))}
        {timeTicks(t0, t0 + tSpan, iw).map((tk) => (
          <text key={tk.t} x={x(tk.t)} y={H - M.b + 16} className="tick" textAnchor="middle">
            {tk.label}
          </text>
        ))}
        <text x={14} y={M.t + ih / 2} className="axis-title" textAnchor="middle" transform={`rotate(-90 14 ${M.t + ih / 2})`}>
          Expected move (bp)
        </text>
        <text x={M.l + iw / 2} y={H - 4} className="axis-title" textAnchor="middle">
          Snapshot time (ET)
        </text>
        {watermark && (
          <text x={M.l + iw / 2} y={M.t + ih / 2} className="watermark" textAnchor="middle" dominantBaseline="middle">
            {watermark}
          </text>
        )}
        {gaps.map((g) => (
          <g key={g.from}>
            <rect x={x(g.from)} y={M.t} width={Math.max(2, x(g.to) - x(g.from))} height={ih} fill="url(#gap-hatch)" className="gap" />
            {x(g.to) - x(g.from) > 34 && (
              <text x={(x(g.from) + x(g.to)) / 2} y={M.t + 12} className="tick" textAnchor="middle">
                gap
              </text>
            )}
          </g>
        ))}
        {built.map((s) =>
          s.segments.map((seg, i) => (
            <g key={`${s.key}-${i}`} className={s.className}>
              {seg.length > 1 && <path d={path(seg)} className="line" />}
              {seg.length <= 3 && seg.map((p) => <circle key={p.t} cx={x(p.t)} cy={y(p.v)} r={3} className="dot" />)}
              {seg.filter((p) => p.rebuilt).map((p) => (
                <circle key={`r${p.t}`} cx={x(p.t)} cy={y(p.v)} r={4} className="rebuilt-dot" />
              ))}
            </g>
          )),
        )}
      </svg>
      {rebuiltCount > 0 && (
        <p className="small">
          <span className="key-rebuilt" aria-hidden="true" /> Hollow circles: {rebuiltCount} snapshot
          {rebuiltCount > 1 ? "s" : ""} rebuilt after the fact from 1-minute candlesticks, not captured live. Rebuilt
          snapshots are never used in the track record.
        </p>
      )}
      <details className="chart-data">
        <summary>Chart data ({points.length} snapshots{gaps.length ? `, ${gaps.length} gap${gaps.length > 1 ? "s" : ""}` : ""})</summary>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Snapshot (ET)</th>
                {series.map((s) => (
                  <th scope="col" key={s.key} className="r">{s.name}</th>
                ))}
                {showGap && <th scope="col" className="r">Gap</th>}
                {showGap && <th scope="col" className="r">Band</th>}
              </tr>
            </thead>
            <tbody>
              {[...points].reverse().map((p) => (
                <tr key={p.t}>
                  <td>
                    {fmtDateTimeET(p.t)}
                    {p.rebuilt && <Badge className="badge-gap">rebuilt</Badge>}
                  </td>
                  {series.map((s) => (
                    <td key={s.key} className="r num">{fmtBp(p[s.key])}</td>
                  ))}
                  {showGap && <td className="r num">{fmtBp(p.gap_bp)}</td>}
                  {showGap && <td className="r num">{p.band_bp == null ? "n/a" : `\u00b1${fmtBpAbs(p.band_bp)}`}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
