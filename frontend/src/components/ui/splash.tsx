"use client";

import { useEffect } from "react";
import { LogoLoader } from "@/components/ui/logo-loader";

const MIN_MS = 400;
const MAX_MS = 1200;

/**
 * First-visit splash. The markup is in the server HTML and hidden by CSS; an inline script in <head> turns it on
 * (html[data-splash]) only when this browser session has not seen it and the visitor is not a bot.
 * It stays between 400ms and 1.2s, then fades out (opacity + scale 1 to 1.04, 300ms). The page renders
 * underneath, so SEO and LCP are unaffected.
 */
export function Splash() {
  useEffect(() => {
    const root = document.documentElement;
    if (!root.hasAttribute("data-splash")) return;

    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      root.setAttribute("data-splash-out", "");
      setTimeout(() => {
        root.removeAttribute("data-splash");
        root.removeAttribute("data-splash-out");
        try {
          sessionStorage.setItem("ft-splash", "1");
        } catch {}
      }, 300);
    };

    // performance.now() counts from the start of navigation, so MIN/MAX are measured from the first paint of the splash.
    const schedule = () => {
      const wait = Math.max(0, MIN_MS - performance.now());
      setTimeout(finish, wait);
    };
    const hardStop = setTimeout(finish, Math.max(0, MAX_MS - performance.now()));
    if (document.readyState === "complete") schedule();
    else window.addEventListener("load", schedule, { once: true });
    return () => clearTimeout(hardStop);
  }, []);

  return (
    <div id="ft-splash" aria-hidden="true">
      <LogoLoader size="lg" label />
      <span className="inline-block w-[280px] text-center font-display text-2xl font-extrabold tracking-tight">
        <span className="text-brand">Freya</span> <span className="text-ink">Trading</span>
      </span>
    </div>
  );
}
