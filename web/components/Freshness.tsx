"use client";
import { useEffect, useState } from "react";
import { ageSeconds, fmtAge } from "@/lib/time";
import { Badge } from "@/components/ui/badge-clean";

/** Age of a data timestamp, judged at view time. Shows a "Stale" tag (a word,
 * not only a color) when older than maxAgeSeconds. */
export function Freshness({ asOf, maxAgeSeconds }: { asOf: string | null; maxAgeSeconds: number }) {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    setNow(new Date());
    const id = setInterval(() => setNow(new Date()), 60_000);
    return () => clearInterval(id);
  }, []);
  if (!asOf) return <Badge tone="warning" className="badge-gap">No data</Badge>;
  if (!now) return null;
  const age = ageSeconds(asOf, now);
  const stale = age > maxAgeSeconds;
  return (
    <>
      <span className="muted">({fmtAge(age)})</span>
      {stale && <Badge tone="warning" className="badge-gap">Stale</Badge>}
    </>
  );
}
