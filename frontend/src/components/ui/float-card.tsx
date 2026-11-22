"use client";

import { useRef } from "react";
import { cn } from "@/lib/utils";

/**
 * Premium 3D hover: the card lifts 4px and tilts toward the pointer. It stays still otherwise.
 * Pure CSS transform (see .float-card in globals.css) driven by two CSS variables, so a page with dozens of cards
 * costs no animation-library work on load. Touch devices and "reduce motion" get no tilt.
 * Wrap browsing cards only (product cards, tiles, promos), never forms or checkout panels.
 */
export function FloatCard({
  children,
  className,
  tilt = 6,
}: {
  children: React.ReactNode;
  /** Kept so existing call sites stay valid: cards no longer need a per-card seed. */
  seed?: string;
  className?: string;
  /** Max tilt in degrees on hover. */
  tilt?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);

  const onMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.pointerType !== "mouse") return;
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const px = (e.clientX - r.left) / r.width;
    const py = (e.clientY - r.top) / r.height;
    el.style.setProperty("--rx", `${((0.5 - py) * tilt * 2).toFixed(2)}deg`);
    el.style.setProperty("--ry", `${((px - 0.5) * tilt * 2).toFixed(2)}deg`);
  };
  const onLeave = () => {
    const el = ref.current;
    if (!el) return;
    el.style.setProperty("--rx", "0deg");
    el.style.setProperty("--ry", "0deg");
  };

  return (
    <div ref={ref} className={cn("float-card", className)} onPointerMove={onMove} onPointerLeave={onLeave}>
      {children}
    </div>
  );
}
