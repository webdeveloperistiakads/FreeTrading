"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

function split(ms: number) {
  const total = Math.max(0, Math.floor(ms / 1000));
  return {
    h: Math.floor(total / 3600),
    m: Math.floor((total % 3600) / 60),
    s: total % 60,
  };
}
const pad = (n: number) => String(n).padStart(2, "0");

/** Live countdown. Hours and minutes boxes are dark; the seconds box is orange. */
export function Countdown({
  endsAt,
  size = "md",
  className,
}: {
  endsAt: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  const [left, setLeft] = useState<number | null>(null);

  useEffect(() => {
    const end = new Date(endsAt).getTime();
    const tick = () => setLeft(end - Date.now());
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [endsAt]);

  const { h, m, s } = split(left ?? 0);
  const box = {
    sm: "h-7 min-w-8 px-1.5 text-[13px]",
    md: "h-9 min-w-10 px-2 text-base",
    lg: "h-14 min-w-16 px-3 text-3xl",
  }[size];
  const cell = (v: number, tone: "dark" | "brand", label: string) => (
    <span
      className={cn(
        "inline-flex items-center justify-center rounded-lg font-display font-extrabold tabular-nums text-white",
        box,
        tone === "dark" ? "bg-ink" : "bg-brand",
      )}
      aria-hidden="true"
      data-unit={label}
    >
      {left === null ? "--" : pad(v)}
    </span>
  );
  const sep = <span className="font-bold text-muted" aria-hidden="true">:</span>;

  return (
    <span
      role="timer"
      className={cn("inline-flex items-center gap-1.5", className)}
      aria-label={left === null ? "Countdown" : `${h} hours ${m} minutes ${s} seconds left`}
    >
      {cell(h, "dark", "h")}
      {sep}
      {cell(m, "dark", "m")}
      {sep}
      {cell(s, "brand", "s")}
    </span>
  );
}
