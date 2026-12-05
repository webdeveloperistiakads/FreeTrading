"use client";

import { cn } from "@/lib/utils";
import { useCountdown } from "@/lib/time/useCountdown";
import { RibbonDigit } from "./RibbonDigit";

const sizes = {
  sm: { box: "h-7 w-9 text-[0.8125rem]", label: "text-[0.5625rem]", gap: "gap-1" },
  md: { box: "h-9 w-12 text-base", label: "text-[0.625rem]", gap: "gap-1.5" },
  lg: { box: "h-14 w-[4.25rem] text-3xl", label: "text-[0.625rem]", gap: "gap-2" },
} as const;

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/**
 * THE flash sale countdown. Three equal boxes (hours, minutes, seconds) with the Ribbon Slice digits.
 * Used by the home hero card, the flash sale page and strip, product pages and landing pages.
 *  - surface "onLight" (default): hours and minutes dark, seconds orange.
 *  - surface "onBrand": for orange backgrounds, all three dark.
 *  - labels: Hours / Minutes / Seconds captions under the boxes.
 *  - onEnd: called once when the time reaches zero.
 */
export function FlashCountdown({
  endsAt,
  size = "md",
  surface = "onLight",
  labels = false,
  onEnd,
  className,
}: {
  endsAt: string | number;
  size?: "sm" | "md" | "lg";
  surface?: "onLight" | "onBrand";
  labels?: boolean;
  onEnd?: () => void;
  className?: string;
}) {
  const { hours, minutes, seconds, ready, instant, ended } = useCountdown(endsAt, onEnd);
  const sz = sizes[size];
  const onBrand = surface === "onBrand";

  const hourDigits = String(hours).padStart(hours > 99 ? 3 : 2, "0");
  const digitsOf = (n: number) => String(n).padStart(2, "0");

  const cell = (digits: string, tone: "dark" | "brand", unit: string) => (
    <span className="flex flex-col items-center gap-1" data-unit={unit}>
      <span
        aria-hidden="true"
        className={cn(
          "relative inline-flex items-center justify-center overflow-hidden rounded-lg font-display font-extrabold leading-none text-white [font-variant-numeric:tabular-nums]",
          sz.box,
          tone === "dark" || onBrand
            ? "bg-gradient-to-b from-strong to-slate-deep shadow-[0_6px_14px_-6px_rgb(0_0_0/0.55)] ring-1 ring-white/10"
            : "bg-gradient-to-b from-brand to-brand-hover shadow-[0_6px_14px_-6px_var(--brand)]",
        )}
      >
        {ready ? (
          // Keyed from the right so the slots keep their identity when the hours get a third digit.
          [...digits].map((d, i) => <RibbonDigit key={digits.length - i} value={d} instant={instant} />)
        ) : (
          <span>--</span>
        )}
        <span className="pointer-events-none absolute inset-x-0 top-0 h-1/2 bg-white/[0.07]" />
      </span>
      {labels && <span className={cn("font-semibold uppercase tracking-wider", sz.label, onBrand ? "text-white/80" : "text-muted")}>{unit}</span>}
    </span>
  );

  const colon = (
    <span
      aria-hidden="true"
      className={cn("inline-flex items-center justify-center font-display font-extrabold leading-none", sz.box.split(" ").filter((c) => c.startsWith("h-") || c.startsWith("text-")).join(" "), onBrand ? "text-white/80" : "text-muted", labels && "mb-4")}
    >
      :
    </span>
  );

  // Said by screen readers; it only changes when the minute changes, never every second.
  const spoken = !ready ? "Flash sale countdown" : ended ? "Flash sale has ended" : `Flash sale ends in ${plural(hours, "hour")} ${plural(minutes, "minute")}`;

  return (
    <span role="timer" aria-live="off" className={cn("inline-flex items-start", sz.gap, className)}>
      <span className="sr-only">{spoken}</span>
      {cell(hourDigits, "dark", "Hours")}
      {colon}
      {cell(digitsOf(minutes), "dark", "Minutes")}
      {colon}
      {cell(digitsOf(seconds), "brand", "Seconds")}
    </span>
  );
}
