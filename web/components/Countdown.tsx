"use client";
import { useEffect, useState } from "react";
import { countdown } from "@/lib/time";

/** Time left until the decision, computed on the viewer's clock. */
export function Countdown({ decisionTime }: { decisionTime: string }) {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    setNow(new Date());
    const id = setInterval(() => setNow(new Date()), 30_000);
    return () => clearInterval(id);
  }, []);
  if (!now) return <span className="muted">&nbsp;</span>;
  const c = countdown(decisionTime, now);
  return c.passed ? (
    <span>Decision released; awaiting the outcome record</span>
  ) : (
    <span>
      in <span className="num">{c.text}</span>
    </span>
  );
}
