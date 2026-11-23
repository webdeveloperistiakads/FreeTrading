"use client";

import { useEffect, useState } from "react";

export interface TrackStep {
  state?: "done" | "err";
  title: string;
  /** Text under the title. "@time" is replaced with the visitor's current local time. */
  sub: string;
}

/** The "tracking" status card: 4 thin progress bars (green done, orange moving shine = the problem step, grey not yet). */
export function TrackingSteps({ title, subtitle, tag, steps }: { title: string; subtitle: string; tag: string; steps: TrackStep[] }) {
  const [time, setTime] = useState("");
  useEffect(() => {
    setTime(new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }));
  }, []);
  return (
    <div className="er-track">
      <div className="er-track-h">
        <div>
          <b>{title}</b>
          <br />
          <small>{subtitle}</small>
        </div>
        <span className="er-tag">{tag}</span>
      </div>
      <ol className="er-steps" style={{ listStyle: "none", margin: 0, padding: 0 }}>
        {steps.map((s) => (
          <li key={s.title} className={`er-step${s.state ? ` er-step-${s.state}` : ""}`}>
            <div className="er-bar" />
            <b>{s.title}</b>
            <span suppressHydrationWarning>{s.sub === "@time" ? time || " " : s.sub}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
