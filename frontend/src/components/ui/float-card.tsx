"use client";

import { motion, useMotionValue, useReducedMotion, useSpring, useTransform } from "framer-motion";
import { useRef } from "react";
import { cn } from "@/lib/utils";

/** Small stable number from a string, so every card floats on its own rhythm without hydration mismatches. */
function hash(seed: string): number {
  let h = 0;
  for (let i = 0; i < seed.length; i++) h = (h * 31 + seed.charCodeAt(i)) >>> 0;
  return h;
}

/**
 * Premium 3D hover: the card lifts and tilts toward the pointer with a soft spring. It stays still otherwise. Respects "reduce motion". Wrap browsing cards only
 * (product cards, tiles, promos), never forms or checkout panels.
 */
export function FloatCard({
  children,
  seed = "card",
  className,
  tilt = 6,
  float = false,
}: {
  children: React.ReactNode;
  seed?: string;
  className?: string;
  /** Max tilt in degrees on hover. */
  tilt?: number;
  /** Idle up-and-down drift. Off by default: cards only move when you hover them. */
  float?: boolean;
}) {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  const px = useMotionValue(0.5);
  const py = useMotionValue(0.5);
  const sx = useSpring(px, { stiffness: 220, damping: 22 });
  const sy = useSpring(py, { stiffness: 220, damping: 22 });
  const rotateY = useTransform(sx, [0, 1], [-tilt, tilt]);
  const rotateX = useTransform(sy, [0, 1], [tilt, -tilt]);

  const h = hash(seed);
  const duration = 5 + (h % 25) / 10; // 5.0s to 7.4s
  const delay = -((h >> 3) % 50) / 10; // negative delay = already mid-float on first paint
  const amplitude = 4 + (h % 3); // 4 to 6px

  if (reduce) return <div className={className}>{children}</div>;

  return (
    <motion.div
      ref={ref}
      className={cn("[transform-style:preserve-3d]", className)}
      style={{ rotateX, rotateY, transformPerspective: 900 }}
      animate={float ? { y: [0, -amplitude, 0] } : undefined}
      transition={{ duration, delay, repeat: Infinity, ease: "easeInOut" }}
      whileHover={{ scale: 1.025, transition: { duration: 0.25 } }}
      onPointerMove={(e) => {
        if (e.pointerType !== "mouse") return;
        const r = ref.current?.getBoundingClientRect();
        if (!r) return;
        px.set((e.clientX - r.left) / r.width);
        py.set((e.clientY - r.top) / r.height);
      }}
      onPointerLeave={() => {
        px.set(0.5);
        py.set(0.5);
      }}
    >
      {children}
    </motion.div>
  );
}
