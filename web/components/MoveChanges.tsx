import { ChangeSummary } from "@/components/ui/change-summary-clean";
import { LOOKBACK_HOURS, moveChanges } from "@/lib/changes";
import type { Upcoming } from "@/lib/schema";

/** How each meeting's Kalshi expected move has moved since an earlier
 * snapshot. Tones stay neutral: a higher or lower rate path is neither good
 * nor bad, and the words carry the direction. */
export function MoveChanges({ upcoming }: { upcoming: Upcoming[] }) {
  const set = moveChanges(upcoming);
  if (!set.since) return null;
  return (
    <div className="move-changes">
      <ChangeSummary
        title={set.sinceLabel}
        changes={set.changes.map((c) => ({ label: c.label, change: c.change, tone: "neutral" as const }))}
      />
      <p className="small muted">
        Change in Kalshi&apos;s expected move for each meeting, against the{" "}
        {set.fullLookback
          ? `last snapshot at least ${LOOKBACK_HOURS} h before the latest one`
          : `first snapshot (collection began less than ${LOOKBACK_HOURS} h ago)`}
        .
      </p>
    </div>
  );
}
