import type { Metadata } from "next";
import { loadLatest } from "@/lib/data";
import { fmtBp, fmtBpAbs, fmtCents, fmtPct, fmtDateTimeET } from "@/lib/format";
import ex from "@/lib/worked-example.json";
import { Badge } from "@/components/ui/badge-clean";

export const revalidate = 300;
export const metadata: Metadata = { title: "Methodology: macropricer" };

const n4 = (x: number | null) => (x == null ? "n/a" : x.toFixed(4));

export default async function MethodologyPage() {
  const { data } = await loadLatest();
  const a = data.assumptions;
  const feeNote = !a.kalshi_fee_verified && <strong className="caveat"> (fee rate unverified)</strong>;
  const tickNote = !a.zq_tick_verified && <strong className="caveat"> (tick size unverified)</strong>;
  const openBp = 25 + a.open_bucket_extra_bp;

  return (
    <div className="page">
      <div className="page-head">
        <h1>Methodology</h1>
        <p>
          How the site turns quotes into an expected move for each FOMC decision, and what could make the numbers
          wrong.
        </p>
        <ul className="toc" aria-label="On this page">
          <li><a href="#kalshi">Kalshi expected move</a></li>
          <li><a href="#futures">Futures</a></li>
          <li><a href="#friction">Friction band</a></li>
          <li><a href="#example">Worked example</a></li>
          <li><a href="#timing">Snapshots and timing</a></li>
          <li><a href="#sources">Sources</a></li>
          <li><a href="#limits">What could be wrong</a></li>
        </ul>
      </div>

      <section id="kalshi" className="block-section" aria-labelledby="kalshi-h">
        <h2 id="kalshi-h">Kalshi expected move</h2>
        <p>
          Kalshi&apos;s Fed decision series lists mutually exclusive outcomes for each meeting: cut more than 25 bp, cut
          25 bp, no change, hike 25 bp, hike more than 25 bp. Each contract pays $1 if its outcome happens.
        </p>
        <ul>
          <li>Each outcome&apos;s probability starts from the midpoint of its best bid and ask, never the last trade.</li>
          <li>
            If one side of a book is empty, that side is set to 0¢ (no bid) or 100¢ (no ask) and the outcome is flagged.
            If both sides are empty or the book is crossed, the event is marked incomplete and no expected move is shown.
          </li>
          <li>
            Midpoints rarely sum to exactly 100%. The raw sum is shown, then the midpoints are scaled to sum to 100%.
          </li>
          <li>
            Open-ended outcomes (&quot;more than 25 bp&quot;) are valued at ±{openBp} bp. This is an assumption; a larger move
            would raise the expected move&apos;s magnitude.
          </li>
        </ul>
        <p className="formula">expected move (bp) = Σ probabilityᵢ × moveᵢ</p>
      </section>

      <section id="futures" className="block-section" aria-labelledby="futures-h">
        <h2 id="futures-h">Futures: comparison pending data licensing</h2>
        <p>
          The comparison leg uses CME 30-Day Federal Funds futures (ZQ). CME market data cannot be republished without a
          licence, and no free source permits publishing it, so futures values are not shown on this site until a licence
          is in place. The method below is implemented and tested, and is shown on synthetic data in the{" "}
          <a href="#example">worked example</a>.
        </p>
        <p>
          A ZQ contract settles at 100 minus the average daily effective federal funds rate (EFFR) for its month. For a
          meeting on day <i>d</i> of an <i>N</i>-day month, with the new rate effective the day after the decision:
        </p>
        <p className="formula">{`average = 100 − price
r_post  = (N × average − sum of daily rates through day d) / (N − d)
move    = (r_post − r_pre) × 100 bp`}</p>
        <ul>
          <li>
            <i>r_pre</i> is the latest published EFFR, or the rate implied after the previous meeting when several meetings
            are chained. Days already past use the published fixings.
          </li>
          <li>
            Late in a month the formula magnifies price errors by N/(N − d). If that exceeds {a.late_month_amplification} and
            the next month has no meeting, the next month&apos;s contract is used instead, since its average is all post-meeting.
          </li>
          <li>If a fixing or contract is missing, the meeting is flagged and not computed; nothing is filled in.</li>
          <li>
            One futures tick is {a.zq_tick} in price{tickNote}. CME specifications list a finer tick for the front month;
            this has not been confirmed from CME directly.
          </li>
        </ul>
      </section>

      <section id="friction" className="block-section" aria-labelledby="friction-h">
        <h2 id="friction-h">Friction band</h2>
        <p>
          A gap between the two expected moves only matters if it is larger than the cost of trading across it. The band
          adds three costs, each converted to basis points of expected move:
        </p>
        <ul>
          <li>
            <strong>Kalshi spread:</strong> crossing half the bid/ask on each outcome, weighted by how much that outcome&apos;s
            price moves the expected move.
          </li>
          <li>
            <strong>Kalshi fee:</strong> the taker fee {a.kalshi_taker_fee_coef} × P × (1 − P) per contract, weighted the same
            way{feeNote}. Kalshi&apos;s fee schedule could not be retrieved to confirm the rate.
          </li>
          <li>
            <strong>Futures:</strong> one tick ({a.zq_tick}){tickNote}, times the amplification N/(N − d).
          </li>
        </ul>
        <p className="formula">{`band = Σ |moveᵢ − E| / S × half-spreadᵢ
     + Σ |moveᵢ − E| / S × feeᵢ
     + tick × 100 × N/(N − d)          (S = raw sum of midpoints)`}</p>
        <p>
          The two quotes are compared only if they were captured within {Math.round(a.pairing_window_seconds / 60)} minutes
          of each other. A gap inside the band is labeled &quot;within frictions&quot;; a larger one is labeled &quot;exceeds
          frictions&quot;. A gap that exceeds frictions is not a conclusion: the contracts settle on different things (a
          target-range decision versus a monthly rate average), and either price can carry risk premia or stale quotes.
        </p>
      </section>

      <section id="example" className="block-section" aria-labelledby="example-h">
        <h2 id="example-h">Worked example</h2>
        <div className="example">
          <p className="synthetic-tag">{ex.label}</p>
          <p className="small">
            A hypothetical meeting on day {ex.meeting.day} of a {ex.meeting.days_in_month}-day month, quotes taken at the
            same moment. The numbers are computed by the site&apos;s own code, so they show the method, not a market.
          </p>

          <h3>1. Kalshi</h3>
          <div className="table-wrap">
            <table className="compact">
              <caption>Synthetic order book</caption>
              <thead>
                <tr>
                  <th scope="col">Outcome</th>
                  <th scope="col" className="r">Move used</th>
                  <th scope="col" className="r">Bid / ask</th>
                  <th scope="col" className="r">Midpoint</th>
                  <th scope="col" className="r">Normalized</th>
                </tr>
              </thead>
              <tbody>
                {ex.kalshi.rows.map((r) => (
                  <tr key={r.label}>
                    <th scope="row">
                      {r.label}
                      {r.flags.includes("one_sided_no_bid") && <Badge className="badge-gap">no bid</Badge>}
                    </th>
                    <td className="r num">{fmtBp(r.move_bp, 0)}</td>
                    <td className="r num">{fmtCents(r.bid)} / {fmtCents(r.ask)}</td>
                    <td className="r num">{fmtCents(r.mid)}</td>
                    <td className="r num">{fmtPct(r.probability)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Midpoints sum to <span className="num">{fmtPct(ex.kalshi.raw_sum)}</span>, so each is divided by{" "}
            {n4(ex.kalshi.raw_sum)}. Expected move:{" "}
            <strong className="num">{fmtBp(ex.kalshi.expected_move_bp, 2)}</strong>.
          </p>

          <h3>2. Futures</h3>
          <ol className="small">
            {ex.futures.steps.map((st) => (
              <li key={st}><code>{st}</code></li>
            ))}
          </ol>
          <p>
            Futures expected move: <strong className="num">{fmtBp(ex.futures.move_bp, 2)}</strong>.
          </p>

          <h3>3. Gap and band</h3>
          <p>
            Gap = Kalshi − futures = {fmtBp(ex.kalshi.expected_move_bp, 2)} − ({fmtBp(ex.futures.move_bp, 2)}) ={" "}
            <strong className="num">{fmtBp(ex.comparison.gap_bp, 2)}</strong>.
          </p>
          <p>
            Band = spread {fmtBpAbs(ex.band.kalshi_spread_bp, 2)} + fee {fmtBpAbs(ex.band.kalshi_fee_bp, 2)}
            {!ex.assumptions.fee_verified && <strong className="caveat"> (fee rate unverified)</strong>} + one tick{" "}
            {fmtBpAbs(ex.band.futures_tick_bp, 2)}
            {!ex.assumptions.tick_verified && <strong className="caveat"> (tick size unverified)</strong>} ={" "}
            <strong className="num">±{fmtBpAbs(ex.band.total_bp, 2)}</strong>.
          </p>
          <p>
            Result: |gap| {fmtBpAbs(ex.comparison.gap_bp, 2)} {ex.comparison.label === "within frictions" ? "≤" : ">"} band{" "}
            {fmtBpAbs(ex.band.total_bp, 2)}, so the label is <strong>{ex.comparison.label}</strong>.
          </p>
        </div>
      </section>

      <section id="timing" className="block-section" aria-labelledby="timing-h">
        <h2 id="timing-h">Snapshots and timing</h2>
        <ul>
          <li>
            A scheduled GitHub Actions job captures quotes every 30 minutes on weekdays from 7 a.m. to 7 p.m. ET, hourly
            otherwise, and every 5 minutes from noon to 2 p.m. ET on decision days. GitHub can delay or skip scheduled runs;
            a missed run shows as a gap in the history, never as a filled-in value.
          </li>
          <li>Every snapshot is appended to a file in the public repository and never edited.</li>
          <li>
            Collection began {data.collection_started ? fmtDateTimeET(data.collection_started) : "recently"}. Nothing
            earlier is shown.
          </li>
          <li>
            Decisions are taken as 2:00 p.m. ET (New York time, adjusted for daylight saving). All times on the site are ET.
          </li>
          <li>
            A source is labeled stale when its latest good value is older than{" "}
            {Math.round(a.stale_after_seconds.kalshi / 60)} minutes (Kalshi) or{" "}
            {Math.round(a.stale_after_seconds.effr / 86400)} days (EFFR), judged when you load the page. If a fetch
            fails, the last good value is shown with its own timestamp.
          </li>
        </ul>
      </section>

      <section id="sources" className="block-section" aria-labelledby="sources-h">
        <h2 id="sources-h">Sources</h2>
        <ul>
          <li>Kalshi public market data API, displayed with Kalshi&apos;s permission.</li>
          <li>Effective federal funds rate and target range: Federal Reserve Bank of New York.</li>
          <li>FOMC meeting calendar: Federal Reserve Board.</li>
          <li>
            CME fed funds futures: not shown pending a data licence. The Atlanta Fed Market Probability Tracker was
            considered and not used: it estimates the three-month average rate from options, which is not comparable to a
            single meeting&apos;s move.
          </li>
        </ul>
      </section>

      <section id="limits" className="block-section" aria-labelledby="limits-h">
        <h2 id="limits-h">What could be wrong</h2>
        <ul>
          <li>The Kalshi fee rate is assumed, not confirmed; it affects the friction band only.</li>
          <li>The open-ended outcomes are valued at ±{openBp} bp; a 75 bp move would be understated.</li>
          <li>Midpoints are not tradable prices. Thin books can move the midpoint without a trade.</li>
          <li>
            Kalshi&apos;s published terms give a 1:55 p.m. ET close for these markets, while the API reports a later close time.
            The site uses the earlier of the decision time and the API close.
          </li>
          <li>Kalshi lists a December 8, 2027 meeting that the Fed&apos;s published calendar does not yet show.</li>
          <li>
            The actual move is read from the target range; an unscheduled meeting between snapshots would be attributed to
            the next scheduled one.
          </li>
        </ul>
      </section>
    </div>
  );
}
