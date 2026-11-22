"use client";

import { useEffect, useRef, type RefObject } from "react";
import { usePathname } from "next/navigation";

const BOT = /bot|crawl|spider|lighthouse|prerender|preview|headlesschrome|pagespeed|moto g power/i;
const KEY = "ft-truck";

/** The page is ready to be revealed: loaded, or its first hero photo has been decoded. */
function pageReady() {
  if (document.readyState === "complete") return true;
  const img = document.querySelector<HTMLImageElement>('section[aria-label="Featured"] img');
  return Boolean(img && img.complete && img.naturalWidth > 0);
}

type Mode = "full" | "short" | "reduced";

/**
 * Decides when the truck splash runs and drives it.
 *  - first visit to the home page in a browser session: the full sequence; later visits: the short one (0.8s)
 *  - never on other pages, never for search-engine bots, never when the page is opened with a #hash
 *  - prefers-reduced-motion: no morph and no drive, the logo shows for 300ms and the overlay fades out
 *  - click, scroll or any key skips it (the truck drives off in 0.3s)
 * A script in <head> sets html[data-truck] before the first paint on a full page load (so the overlay covers the page from
 * the start). Client-side navigation to "/" is handled here. The animation code is imported lazily.
 */
export function useSplashOnce(rootRef: RefObject<HTMLDivElement | null>) {
  const pathname = usePathname();
  const first = useRef(true);
  const busy = useRef(false);

  useEffect(() => {
    const html = document.documentElement;
    const root = rootRef.current;
    if (!root || busy.current) return;

    let mode: Mode | null = null;
    let t0 = performance.now();
    if (first.current) {
      first.current = false;
      const m = html.getAttribute("data-truck");
      if (m === "full" || m === "short" || m === "reduced") mode = m;
      const stamp = (window as unknown as { __ftT0?: number }).__ftT0;
      if (typeof stamp === "number") t0 = stamp;
    } else if (pathname === "/" && !location.hash && !BOT.test(navigator.userAgent)) {
      // client-side navigation back to the home page
      let seen = false;
      try {
        seen = Boolean(sessionStorage.getItem(KEY));
      } catch {}
      mode = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "reduced" : seen ? "short" : "full";
      html.setAttribute("data-truck", mode);
    }
    if (!mode) return;

    busy.current = true;
    const cleanup = () => {
      html.removeAttribute("data-truck");
      html.removeAttribute("data-truck-reveal");
      html.removeAttribute("data-truck-out");
      root.removeAttribute("data-ready");
      root.removeAttribute("data-truck-wipe");
      root.style.clipPath = "";
      try {
        sessionStorage.setItem(KEY, "1");
      } catch {}
      busy.current = false;
    };

    const removers: (() => void)[] = [];
    let run: { skip: () => void; markReady: () => void; destroy: () => void } | null = null;
    let cancelled = false;
    const timers: ReturnType<typeof setTimeout>[] = [];

    if (mode === "reduced") {
      // the logo shows for 300ms, then the overlay fades out (no morph, no drive)
      timers.push(
        setTimeout(() => {
          html.setAttribute("data-truck-out", "");
          html.setAttribute("data-truck-reveal", "");
          timers.push(setTimeout(cleanup, 250));
        }, 300),
      );
    } else {
      const born = performance.now();
      const skip = (e: Event) => {
        // ignore scroll events fired by scroll restoration right after load
        if (e.type === "scroll" && performance.now() - born < 300) return;
        run?.skip();
      };
      for (const ev of ["pointerdown", "wheel", "touchmove", "keydown", "scroll"] as const) {
        window.addEventListener(ev, skip, { passive: true });
        removers.push(() => window.removeEventListener(ev, skip));
      }
      const onLoad = () => run?.markReady();
      if (document.readyState !== "complete") {
        window.addEventListener("load", onLoad, { once: true });
        removers.push(() => window.removeEventListener("load", onLoad));
      }
      // hard stop: if the animation code never arrives, the overlay is removed after 2.5s
      timers.push(
        setTimeout(() => {
          if (!run) {
            html.setAttribute("data-truck-out", "");
            html.setAttribute("data-truck-reveal", "");
            timers.push(setTimeout(cleanup, 250));
          }
        }, 2500),
      );
      void import("@/components/loading/truck-timeline").then(({ runTruck }) => {
        if (cancelled) return;
        run = runTruck(root, mode as "full" | "short", { t0, ready: pageReady, onDone: cleanup });
      });
    }

    return () => {
      cancelled = true;
      removers.forEach((r) => r());
      timers.forEach(clearTimeout);
      run?.destroy();
      if (busy.current) cleanup();
    };
  }, [pathname, rootRef]);
}
