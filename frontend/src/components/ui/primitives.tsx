"use client";

import { motion, useReducedMotion } from "framer-motion";
import { Check, Minus, Plus } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import type { OrderEvent } from "@/types";
import { formatDateTime } from "@/lib/format";
import { LiquidButton } from "@/components/ui/LiquidButton";

/* ---------- StatusChip: icon + text, never colour alone ---------- */
const chipTone = {
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
  brand: "bg-brand-soft text-brand",
  neutral: "bg-black/5 text-muted",
} as const;

export function StatusChip({
  tone = "neutral",
  children,
  className,
}: {
  tone?: keyof typeof chipTone;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold", chipTone[tone], className)}>
      {children}
    </span>
  );
}

/* ---------- QuantityStepper ---------- */
export function QuantityStepper({
  value,
  onChange,
  min = 1,
  max = 99,
  label = "Quantity",
}: {
  value: number;
  onChange: (n: number) => void;
  min?: number;
  max?: number;
  label?: string;
}) {
  const btn = "size-9 rounded-lg p-0 disabled:opacity-40";
  return (
    <div role="group" aria-label={label} className="inline-flex items-center rounded-control border border-line bg-surface p-0.5">
      <LiquidButton type="button" variant="soft" bare size="none" className={btn} onClick={() => onChange(value - 1)} disabled={value <= min} aria-label="Decrease quantity">
        <Minus size={18} />
      </LiquidButton>
      <output className="w-9 text-center text-sm font-semibold tabular-nums" aria-live="polite">{value}</output>
      <LiquidButton type="button" variant="soft" bare size="none" className={btn} onClick={() => onChange(value + 1)} disabled={value >= max} aria-label="Increase quantity">
        <Plus size={18} />
      </LiquidButton>
    </div>
  );
}

/* ---------- RadioCard ---------- */
export function RadioCard({
  selected,
  disabled,
  onSelect,
  title,
  description,
  badge,
}: {
  selected?: boolean;
  disabled?: boolean;
  onSelect?: () => void;
  title: string;
  description?: string;
  badge?: string;
}) {
  return (
    <LiquidButton
      type="button"
      variant="soft"
      size="none"
      role="radio"
      aria-checked={!!selected}
      disabled={disabled}
      onClick={onSelect}
      className={cn(
        "w-full items-start justify-start gap-3 rounded-card p-4 text-left font-normal",
        selected ? "border-brand bg-brand-soft" : "border-line bg-surface",
        disabled && "cursor-not-allowed border-dashed bg-transparent opacity-70",
      )}
    >
      <span className={cn("mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full border-2", selected ? "border-brand" : "border-line")}>
        {selected && <span className="size-2.5 rounded-full bg-brand" />}
      </span>
      <span className="flex-1">
        <span className="flex items-center justify-between gap-2 text-sm font-semibold">
          {title}
          {badge && <StatusChip>{badge}</StatusChip>}
        </span>
        {description && <span className="mt-0.5 block text-[13px] text-muted">{description}</span>}
      </span>
    </LiquidButton>
  );
}

/* ---------- SegmentedControl ---------- */
export function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: readonly T[];
  value: T;
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex flex-wrap gap-1.5">
      {options.map((o) => (
        <LiquidButton
          key={o}
          type="button"
          variant={o === value ? "dark" : "soft"}
          size="none"
          role="radio"
          aria-checked={o === value}
          onClick={() => onChange(o)}
          className="rounded-full px-4 py-1.5 text-[13px]"
        >
          {o}
        </LiquidButton>
      ))}
    </div>
  );
}

/* ---------- OrderTimeline ---------- */
export function OrderTimeline({
  events,
  orientation = "vertical",
}: {
  events: OrderEvent[];
  orientation?: "vertical" | "horizontal";
}) {
  const reduce = useReducedMotion();
  const currentIdx = events.findIndex((e) => !e.at);
  const horizontal = orientation === "horizontal";
  // Completed steps fill in one after another, 120ms apart: the line grows, then the dot pops.
  const step = 0.12;
  const base = 0.25;
  const line = (i: number, done: boolean, vertical: boolean) => (
    <span className={cn("relative overflow-hidden bg-line", vertical ? "mt-1 w-0.5 flex-1" : "ml-1 h-0.5 flex-1")}>
      {done && (
        <motion.span
          className={cn("absolute inset-0 bg-brand", vertical ? "origin-top" : "origin-left")}
          initial={reduce ? false : vertical ? { scaleY: 0 } : { scaleX: 0 }}
          animate={vertical ? { scaleY: 1 } : { scaleX: 1 }}
          transition={{ duration: 0.2, delay: base + i * step, ease: "easeOut" }}
        />
      )}
    </span>
  );
  return (
    <ol className={cn(horizontal ? "grid gap-2" : "flex flex-col gap-0")} style={horizontal ? { gridTemplateColumns: `repeat(${events.length}, minmax(0, 1fr))` } : undefined}>
      {events.map((e, i) => {
        const done = !!e.at;
        const current = i === currentIdx;
        const dot = (
          <motion.span
            className={cn(
              "flex size-6 shrink-0 items-center justify-center rounded-full border-2",
              done && "border-brand bg-brand text-white",
              current && "border-brand bg-surface ring-4 ring-brand/20",
              !done && !current && "border-line bg-surface",
            )}
            initial={reduce || (!done && !current) ? false : { scale: 0.6 }}
            animate={{ scale: 1 }}
            transition={{ type: "spring", stiffness: 500, damping: 18, delay: base + i * step }}
          >
            {done && <Check size={14} weight="bold" />}
            {current && <span className="size-2 rounded-full bg-brand" />}
          </motion.span>
        );
        const text = (
          <span className={cn("block", horizontal && "mt-2")}>
            <span className={cn("block text-[13px] font-semibold", !done && !current && "text-muted")}>{e.label}</span>
            <span className="block text-xs text-muted">{e.at ? formatDateTime(e.at) : current ? "Next" : "Pending"}</span>
          </span>
        );
        const last = i === events.length - 1;
        return (
          <li key={e.key} aria-current={current ? "step" : undefined} className={cn(horizontal ? "relative" : "flex gap-3 pb-5 last:pb-0")}>
            {horizontal ? (
              <>
                <span className="flex items-center">
                  {dot}
                  {!last && line(i, done, false)}
                </span>
                {text}
              </>
            ) : (
              <>
                <span className="flex flex-col items-center">
                  {dot}
                  {!last && line(i, done, true)}
                </span>
                {text}
              </>
            )}
          </li>
        );
      })}
    </ol>
  );
}

/* ---------- Skeleton ---------- */
export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("skeleton rounded-lg bg-line", className)} aria-hidden="true" />;
}

export function ProductCardSkeleton() {
  return (
    <div className="overflow-hidden rounded-card border border-line bg-surface" aria-busy="true">
      <Skeleton className="aspect-square rounded-none" />
      <div className="space-y-2 p-3">
        <Skeleton className="h-3 w-1/3" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-5 w-1/2" />
      </div>
    </div>
  );
}

/* ---------- EmptyState ---------- */
export function EmptyState({ title, body, action }: { title: string; body?: string; action?: React.ReactNode }) {
  return (
    <div className="rounded-card border border-dashed border-line bg-surface p-10 text-center">
      <h3 className="text-xl">{title}</h3>
      {body && <p className="mx-auto mt-2 max-w-sm text-muted">{body}</p>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}
