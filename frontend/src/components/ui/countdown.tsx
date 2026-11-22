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

/**
 * Live countdown with three equal boxes.
 * onLight (default): hours and minutes dark, seconds orange.
 * onBrand: use on an orange background. All three boxes are dark so none disappears.
 */
export function Countdown({
  endsAt,
  size = "md",
  surface = "onLight",
  className,
}: {
  endsAt: string;
  size?: "sm" | "md" | "lg";
  surface?: "onLight" | "onBrand";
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
  // Fixed width + height so all three boxes are identical; the colon uses the same font size as the digits.
  const box = {
    sm: "h-7 w-8 text-[13px]",
    md: "h-9 w-10 text-base",
    lg: "h-14 w-16 text-3xl",
  }[size];
  const colonSize = { sm: "h-7 text-[13px]", md: "h-9 text-base", lg: "h-14 text-3xl" }[size];
  const onBrand = surface === "onBrand";

  const cell = (v: number, tone: "dark" | "brand", label: string) => (
    <span
      className={cn(
        "inline-flex items-center justify-center rounded-lg font-display font-extrabold leading-none text-white [font-variant-numeric:tabular-nums]",
        box,
        tone === "dark" || onBrand ? "bg-ink" : "bg-brand",
      )}
      aria-hidden="true"
      data-unit={label}
    >
      {left === null ? "--" : pad(v)}
    </span>
  );
  const sep = (
    <span
      className={cn(
        "inline-flex items-center justify-center font-display font-extrabold leading-none",
        colonSize,
        onBrand ? "text-white/70" : "text-muted",
      )}
      aria-hidden="true"
    >
      :
    </span>
  );

  return (
    <span
      role="timer"
      className={cn("inline-flex items-center gap-1", className)}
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
