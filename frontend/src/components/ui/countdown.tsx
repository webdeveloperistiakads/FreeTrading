"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

function split(ms: number) {
  const total = Math.max(0, Math.floor(ms / 1000));
  return { h: Math.floor(total / 3600), m: Math.floor((total % 3600) / 60), s: total % 60 };
}
const pad = (n: number) => String(n).padStart(2, "0");

/** One digit that rolls: the old digit slides up and fades, the new one rises in. */
function Digit({ value, animate }: { value: string; animate: boolean }) {
  return (
    <span className="relative inline-block h-[1.15em] w-[0.64em] overflow-hidden text-center">
      <AnimatePresence initial={false} mode="popLayout">
        <motion.span
          key={value}
          className="absolute inset-0 flex items-center justify-center"
          initial={animate ? { y: "70%", opacity: 0, filter: "blur(2px)" } : false}
          animate={{ y: 0, opacity: 1, filter: "blur(0px)" }}
          exit={animate ? { y: "-70%", opacity: 0, filter: "blur(2px)" } : undefined}
          transition={{ duration: 0.38, ease: [0.22, 1, 0.36, 1] }}
        >
          {value}
        </motion.span>
      </AnimatePresence>
    </span>
  );
}

const sizes = {
  sm: { box: "h-7 w-9 text-[13px]", label: "text-[9px]", gap: "gap-1" },
  md: { box: "h-9 w-12 text-base", label: "text-[10px]", gap: "gap-1.5" },
  lg: { box: "h-14 w-[4.25rem] text-3xl", label: "text-[10px]", gap: "gap-2" },
} as const;

/**
 * Live countdown with three equal boxes and rolling digits.
 * onLight (default): hours and minutes dark, seconds orange.
 * onBrand: for orange backgrounds. All three boxes are dark with a soft highlight.
 * labels: small Hours / Minutes / Seconds captions under the boxes.
 */
export function Countdown({
  endsAt,
  size = "md",
  surface = "onLight",
  labels = false,
  className,
}: {
  endsAt: string;
  size?: "sm" | "md" | "lg";
  surface?: "onLight" | "onBrand";
  labels?: boolean;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const [left, setLeft] = useState<number | null>(null);

  useEffect(() => {
    const end = new Date(endsAt).getTime();
    const tick = () => setLeft(end - Date.now());
    tick();
    // Align ticks to the real second boundary so the seconds roll exactly on time.
    let interval: ReturnType<typeof setInterval> | undefined;
    const start = setTimeout(() => {
      tick();
      interval = setInterval(tick, 1000);
    }, 1000 - (Date.now() % 1000));
    return () => {
      clearTimeout(start);
      if (interval) clearInterval(interval);
    };
  }, [endsAt]);

  const { h, m, s } = split(left ?? 0);
  const sz = sizes[size];
  const onBrand = surface === "onBrand";
  const animate = !reduce;

  const cell = (v: number, tone: "dark" | "brand", unit: string) => (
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
        {left === null ? (
          <span>--</span>
        ) : (
          <>
            <Digit value={pad(v)[0] ?? "0"} animate={animate} />
            <Digit value={pad(v)[1] ?? "0"} animate={animate} />
          </>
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

  return (
    <span
      role="timer"
      className={cn("inline-flex items-start", sz.gap, className)}
      aria-label={left === null ? "Countdown" : `${h} hours ${m} minutes ${s} seconds left`}
    >
      {cell(h, "dark", "Hours")}
      {colon}
      {cell(m, "dark", "Minutes")}
      {colon}
      {cell(s, "brand", "Seconds")}
    </span>
  );
}
