"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import "./capsule-loader.css";

const KEY = "freya_capsule_seen";

/**
 * First visit to any /medicine page in a browser session: a capsule that draws, fills, opens and closes while the page loads.
 * The markup is server-rendered by the medicine layout and switched on by html[data-capsule="on"] (set by an inline script in
 * <head>, before first paint). Client-side navigation into /medicine switches it on from here. Never together with the truck loader.
 */
export function CapsuleLoader() {
  const pathname = usePathname();
  const [gone, setGone] = useState(false);

  useEffect(() => {
    const html = document.documentElement;
    const el = document.getElementById("cap-splash");
    let seen = true;
    try { seen = Boolean(sessionStorage.getItem(KEY)); } catch {}
    const bot = navigator.webdriver || /bot|crawl|spider|lighthouse/i.test(navigator.userAgent);
    if (html.getAttribute("data-capsule") !== "on") {
      // client-side navigation into /medicine
      const canStart = pathname.startsWith("/medicine") && !location.hash && !bot && !seen && html.getAttribute("data-splash") !== "on";
      if (!canStart || !el) {
        setGone(true);
        return;
      }
      html.setAttribute("data-capsule", "on");
    }
    if (!el) {
      setGone(true);
      return;
    }
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const born = performance.now();
    const timers: number[] = [];
    let left = false;

    const onScroll = () => {
      if (performance.now() - born > 300) leave();
    };
    const unbind = () => {
      removeEventListener("pointerdown", leave);
      removeEventListener("keydown", leave);
      removeEventListener("wheel", leave);
      removeEventListener("touchstart", leave);
      removeEventListener("scroll", onScroll);
    };
    const finish = () => {
      unbind();
      try { sessionStorage.setItem(KEY, "1"); } catch {}
      html.removeAttribute("data-capsule"); // restores page scrolling
      setGone(true); // removes the overlay from the DOM
    };
    function leave(e?: Event) {
      if (left) return;
      left = true;
      unbind();
      const bar = el!.querySelector<HTMLElement>(".fs-bar i");
      const fill = Boolean(bar) && !reduced && !e; // a skip leaves at once
      if (bar && fill) {
        const cur = getComputedStyle(bar).transform;
        bar.style.animation = "none";
        bar.style.transform = cur === "none" ? "scaleX(0)" : cur;
        void bar.offsetWidth;
        bar.style.transition = "transform .25s ease-out";
        bar.style.transform = "scaleX(1)";
      }
      timers.push(
        window.setTimeout(() => {
          el!.classList.add("leave");
          el!.addEventListener("animationend", (ev) => {
            if (ev.target === el) finish();
          });
          timers.push(window.setTimeout(finish, 800));
        }, fill ? 250 : 0),
      );
    }
    addEventListener("pointerdown", leave, { passive: true });
    addEventListener("keydown", leave);
    addEventListener("wheel", leave, { passive: true });
    addEventListener("touchstart", leave, { passive: true });
    addEventListener("scroll", onScroll, { passive: true });

    if (reduced) {
      timers.push(window.setTimeout(leave, 400)); // the finished capsule for 400ms, then a 200ms fade
    } else {
      const firstImg = document.querySelector<HTMLImageElement>("main img");
      const imgReady = new Promise<void>((resolve) => {
        if (!firstImg || (firstImg.complete && firstImg.naturalWidth > 0)) return resolve();
        firstImg.addEventListener("load", () => resolve(), { once: true });
        firstImg.addEventListener("error", () => resolve(), { once: true });
      });
      const fontsReady = document.fonts ? document.fonts.ready.then(() => undefined) : Promise.resolve();
      void Promise.all([imgReady, fontsReady]).then(() => {
        timers.push(window.setTimeout(leave, Math.max(0, 1200 - performance.now()))); // performance.now() counts from navigation start
      });
      timers.push(window.setTimeout(leave, Math.max(0, 2400 - performance.now())));
    }
    return () => {
      unbind();
      timers.forEach(clearTimeout);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (gone) return null;
  return (
    <div id="cap-splash" className="cap-fs" role="status" aria-label="Loading Freya Pharmacy">
      <div className="fs-inner">
        <svg className="fs-cap" viewBox="0 0 120 72" aria-hidden="true">
          <line className="sh" x1="44" y1="66" x2="76" y2="66" />
          <g className="rot">
            <g className="hl">
              <path className="fillL" d="M60 22 H35 a14 14 0 0 0 0 28 H60 Z" />
              <path className="s" pathLength={1} d="M60 22 H35 a14 14 0 0 0 0 28 H60" />
              <path className="sheen" d="M31 29.5 H44" />
            </g>
            <g className="hr">
              <path className="s d2" pathLength={1} d="M60 22 H85 a14 14 0 0 1 0 28 H60" />
              <path className="s d3" pathLength={1} d="M60 22 V50" />
              <path className="s d3" pathLength={1} opacity=".5" d="M70 29.5 H82" />
            </g>
          </g>
          <g className="gr">
            <circle cx="60" cy="30" r="1.5" />
            <circle cx="59" cy="36" r="1.2" />
            <circle cx="61" cy="42" r="1.4" />
            <circle cx="60.5" cy="25" r="1" />
          </g>
        </svg>
        <div className="fs-brand">
          <div className="fs-word"><b>Freya</b> Pharmacy</div>
          <div className="fs-bar"><i /></div>
        </div>
        <div className="fs-note">Preparing your pharmacy…</div>
      </div>
    </div>
  );
}
