"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef } from "react";

/**
 * 2px brand-orange bar at the top. Starts when an internal link is clicked, creeps toward 85%,
 * and finishes when the new page arrives. Animates transform and opacity only, never blocks clicks.
 */
function Bar() {
  const ref = useRef<HTMLDivElement>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const progress = useRef(0);
  const pathname = usePathname();
  const search = useSearchParams().toString();

  const paint = (p: number, opacity: number, ms: number) => {
    const el = ref.current;
    if (!el) return;
    el.style.transition = `transform ${ms}ms ease-out, opacity 200ms ease`;
    el.style.transform = `scaleX(${p})`;
    el.style.opacity = String(opacity);
  };

  const start = () => {
    if (timer.current) clearInterval(timer.current);
    progress.current = 0.08;
    paint(0.08, 1, 0);
    timer.current = setInterval(() => {
      progress.current += (0.85 - progress.current) * 0.12;
      paint(progress.current, 1, 250);
    }, 250);
  };

  const done = () => {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
    paint(1, 1, 150);
    setTimeout(() => paint(1, 0, 0), 180);
    setTimeout(() => paint(0, 0, 0), 420);
  };

  // Finish whenever the route changes.
  useEffect(() => {
    if (progress.current > 0) done();
    progress.current = 0;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname, search]);

  // Start on internal link clicks.
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as HTMLElement | null)?.closest("a");
      if (!a || a.target === "_blank" || a.hasAttribute("download")) return;
      const url = new URL(a.href, location.href);
      if (url.origin !== location.origin) return;
      if (url.pathname === location.pathname && url.search === location.search) return;
      start();
    };
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return <div ref={ref} className="route-progress" aria-hidden="true" />;
}

export function RouteProgress() {
  return (
    <Suspense>
      <Bar />
    </Suspense>
  );
}
