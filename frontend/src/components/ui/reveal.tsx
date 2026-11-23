"use client";

import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

/**
 * Fades and rises into place once, when it scrolls into view. Uses the browser's own IntersectionObserver and Web
 * Animations (no animation library), so it adds almost no JavaScript.
 * `index` staggers siblings (default 40ms apart, only the first `max` are delayed, the rest appear together).
 * Opacity and transform only, so nothing shifts layout. With "reduce motion" the content is simply shown.
 */
export function Reveal({
  children,
  index = 0,
  stagger = 0.04,
  max = 8,
  y = 16,
  duration = 0.4,
  disabled = false,
  className,
}: {
  children: React.ReactNode;
  index?: number;
  stagger?: number;
  max?: number;
  y?: number;
  duration?: number;
  /** Render without animation (for example after the first load of a list). */
  disabled?: boolean;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(disabled);

  useEffect(() => {
    if (shown) return;
    const el = ref.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches || typeof IntersectionObserver === "undefined") {
      setShown(true);
      return;
    }
    const io = new IntersectionObserver(
      ([entry]) => {
        if (!entry?.isIntersecting) return;
        io.disconnect();
        el.animate(
          [
            { opacity: 0, transform: `translateY(${y}px)` },
            { opacity: 1, transform: "none" },
          ],
          { duration: duration * 1000, delay: Math.min(index, max - 1) * stagger * 1000, easing: "cubic-bezier(0.22, 1, 0.36, 1)", fill: "backwards" },
        );
        setShown(true);
      },
      { rootMargin: "0px 0px -40px 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, [shown, index, stagger, max, y, duration]);

  return (
    <div ref={ref} className={cn(className, !shown && "opacity-0")} style={shown ? undefined : { transform: `translateY(${y}px)` }}>
      {children}
    </div>
  );
}
