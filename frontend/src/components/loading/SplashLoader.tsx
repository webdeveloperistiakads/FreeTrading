"use client";

import { useEffect, useState } from "react";
import "./splash-loader.css";

/**
 * First-visit home loader. The markup is server-rendered into every page but hidden by CSS; an inline <head> script sets
 * html[data-splash="on"] on the first home visit of a browser session, so it is visible on the very first frame. The
 * drawing is pure CSS. This effect only decides when to leave: page ready (hero image + fonts) and >= 1.2s, or 2.4s at most.
 */
export function SplashLoader() {
  const [gone, setGone] = useState(false);

  useEffect(() => {
    const html = document.documentElement;
    const el = document.getElementById("fs-splash");
    if (html.getAttribute("data-splash") !== "on" || !el) {
      setGone(true);
      return;
    }
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const born = performance.now();
    const timers: number[] = [];
    let left = false;

    const onScroll = () => {
      if (performance.now() - born > 300) leave(); // ignore scroll restoration right after load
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
      try { sessionStorage.setItem("freya_splash_seen", "1"); } catch {}
      html.removeAttribute("data-splash"); // restores page scrolling
      html.removeAttribute("data-splash-reveal");
      setGone(true); // removes the overlay from the DOM
    };
    function leave(e?: Event) {
      if (left) return;
      left = true;
      unbind();
      const bar = el!.querySelector<HTMLElement>(".fs-bar i");
      const fill = Boolean(bar) && !reduced && !e; // a skip (click, key, scroll) leaves at once
      if (bar && fill) {
        // freeze the bar where it is, then complete it to 100% in 0.25s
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
          html.setAttribute("data-splash-reveal", "");
          el!.addEventListener("animationend", (e) => {
            if (e.target === el) finish();
          });
          timers.push(window.setTimeout(finish, 800)); // fallback if animationend never fires
        }, fill ? 250 : 0),
      );
    }

    addEventListener("pointerdown", leave, { passive: true });
    addEventListener("keydown", leave);
    addEventListener("wheel", leave, { passive: true });
    addEventListener("touchstart", leave, { passive: true });
    addEventListener("scroll", onScroll, { passive: true });

    if (reduced) {
      timers.push(window.setTimeout(leave, 400)); // finished truck for 400ms, then a 200ms fade
    } else {
      const img = document.querySelector<HTMLImageElement>('section[aria-label="Featured"] img');
      const imgReady = new Promise<void>((resolve) => {
        if (!img || (img.complete && img.naturalWidth > 0)) return resolve();
        img.addEventListener("load", () => resolve(), { once: true });
        img.addEventListener("error", () => resolve(), { once: true });
      });
      const fontsReady = document.fonts ? document.fonts.ready.then(() => undefined) : Promise.resolve();
      // performance.now() counts from navigation start, which is when the overlay first painted
      void Promise.all([imgReady, fontsReady]).then(() => {
        timers.push(window.setTimeout(leave, Math.max(0, 1200 - performance.now())));
      });
      timers.push(window.setTimeout(leave, Math.max(0, 2400 - performance.now())));
    }

    return () => {
      unbind();
      timers.forEach(clearTimeout);
    };
  }, []);

  if (gone) return null;
  return (
    <div id="fs-splash" className="fs" role="status" aria-label="Loading Freya Trading">
      <div className="fs-inner">
        <svg className="fs-truck" viewBox="0 0 120 60" aria-hidden="true">
          <g className="body">
            <path className="s" pathLength={1} d="M8 44 V14 a4 4 0 0 1 4-4 H70 a2 2 0 0 1 2 2 V44" />
            <path className="s d2" pathLength={1} d="M72 20 H92 a4 4 0 0 1 3.2 1.6 L105 34.5 a4 4 0 0 1 .8 2.4 V42 a2 2 0 0 1-2 2 H102" />
            <path className="s d3" pathLength={1} d="M78 25 H90 L97 34 H78 Z" />
            <path className="s d3" pathLength={1} d="M8 44 H17 M33 44 H83 M99 44 H102" />
            <path className="s d4" pathLength={1} d="M18 32 H38" />
            <path className="s d4" pathLength={1} d="M18 37 H30" />
            <circle className="mark" cx="62" cy="18" r="2.2" />
          </g>
          <g className="wheel">
            <circle className="s d4" pathLength={1} cx="25" cy="45" r="6.5" />
            <path className="s d4" pathLength={1} d="M25 41.5 V48.5" />
          </g>
          <g className="wheel">
            <circle className="s d4" pathLength={1} cx="91" cy="45" r="6.5" />
            <path className="s d4" pathLength={1} d="M91 41.5 V48.5" />
          </g>
          <line className="fs-road" x1="-6" y1="55" x2="126" y2="55" />
        </svg>
        <div className="fs-brand">
          <div className="fs-word">
            <b>Freya</b> Trading
          </div>
          <div className="fs-bar">
            <i />
          </div>
        </div>
      </div>
    </div>
  );
}
