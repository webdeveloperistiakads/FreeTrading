"use client";

import { useEffect, useRef } from "react";

/**
 * Fallback page entrance for browsers WITHOUT the View Transitions API (enter only), done with the
 * browser's own Web Animations so it adds no library code. Browsers that support View Transitions get the
 * richer transitions from globals.css, so this does nothing there.
 * Used by each route group's template.tsx, so it runs on every navigation inside that group.
 */
export function PageTemplate({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if ("startViewTransition" in document) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    ref.current?.animate(
      [
        { opacity: 0, transform: "translateY(12px)" },
        { opacity: 1, transform: "none" },
      ],
      { duration: 320, easing: "cubic-bezier(0.22, 1, 0.36, 1)" },
    );
  }, []);

  return <div ref={ref}>{children}</div>;
}
