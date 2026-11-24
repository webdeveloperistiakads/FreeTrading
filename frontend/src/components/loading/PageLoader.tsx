"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { loaderKey, loaders, variantFor, type LoaderVariant } from "@/lib/page-loaders";
import { shapes } from "./page-loaders/shapes";
import "./page-loader.css";

/** The icon alone, at a small size: for buttons and result areas (Track order, Seller sign-in, Contact send). */
export function PageLoaderInline({ variant, size = 28 }: { variant: LoaderVariant; size?: number | string }) {
  const Shape = shapes[variant];
  return (
    <svg className="pls pli" viewBox="0 0 96 96" width={size} height={size} aria-hidden="true" focusable="false">
      <Shape />
    </svg>
  );
}

/** The full-screen overlay for one variant (markup only; PageLoaderHost drives it). */
export function PageLoader({ variant }: { variant: LoaderVariant }) {
  const Shape = shapes[variant];
  const c = loaders[variant];
  return (
    <div id="page-loader" className="pl" data-v={variant} role="status" aria-label={`Loading ${c.name}`}>
      <div className="pl-col">
        <svg className="pls pl-svg" viewBox="0 0 96 96" aria-hidden="true" focusable="false"><Shape /></svg>
        <div className="pl-label"><b>Freya</b> · {c.name}</div>
        <div className="pl-track"><i /></div>
        <div className="pl-cap">{c.caption}</div>
      </div>
    </div>
  );
}

const seen = (v: LoaderVariant) => { try { return Boolean(sessionStorage.getItem(loaderKey(v))); } catch { return true; } };
const isBot = () => navigator.webdriver || /bot|crawl|spider|lighthouse/i.test(navigator.userAgent);

/**
 * Shows each page's loader once per browser session. Direct visits: the overlay is server-rendered and switched on before first paint
 * by the head script (html[data-pl]). Client navigation: a capture-phase click on a link to one of these pages mounts it at once.
 * Leaves when the new page has rendered and 900 ms have passed (2.0 s at the latest), or on any click / key / wheel / touch.
 */
export function PageLoaderHost() {
  const pathname = usePathname();
  const [variant, setVariant] = useState<LoaderVariant | null>(() => variantFor(pathname));
  const pathRef = useRef(pathname);
  const target = useRef(pathname);
  const fromClick = useRef(false);
  pathRef.current = pathname;

  // Click on a footer (or any) link to a loader page, before the route resolves.
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as Element | null)?.closest?.("a[href]") as HTMLAnchorElement | null;
      if (!a || a.target === "_blank" || a.origin !== location.origin) return;
      const v = variantFor(a.pathname);
      const html = document.documentElement;
      if (!v || a.pathname.replace(/\/+$/, "") === pathRef.current || a.hash || seen(v) || isBot() || html.hasAttribute("data-pl") || html.getAttribute("data-splash") === "on" || html.getAttribute("data-capsule") === "on") return;
      target.current = a.pathname.replace(/\/+$/, "");
      fromClick.current = true;
      html.setAttribute("data-pl", v);
      setVariant(v);
    };
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
  }, []);

  // Direct visits where the head script did not switch it on (already seen, a bot, a hash): remove the overlay.
  useEffect(() => {
    const html = document.documentElement;
    if (variant && html.getAttribute("data-pl") !== variant) setVariant(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!variant) return;
    const html = document.documentElement;
    if (html.getAttribute("data-pl") !== variant) return;
    const el = document.getElementById("page-loader");
    if (!el) return;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const base = fromClick.current ? performance.now() : 0; // direct visits count from navigation start
    const wasClick = fromClick.current;
    fromClick.current = false;
    if (!wasClick) target.current = pathRef.current.replace(/\/+$/, "");
    const timers: number[] = [];
    let left = false;
    let fontsReady = false;
    void (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => { fontsReady = true; });

    const unbind = () => {
      removeEventListener("pointerdown", leave);
      removeEventListener("keydown", leave);
      removeEventListener("wheel", leave);
      removeEventListener("touchstart", leave);
    };
    const finish = () => {
      unbind();
      try { sessionStorage.setItem(loaderKey(variant), "1"); } catch {}
      html.removeAttribute("data-pl"); // restores scrolling
      setVariant(null);
    };
    function leave(e?: Event) {
      if (left) return;
      left = true;
      unbind();
      clearInterval(poll);
      const bar = el!.querySelector<HTMLElement>(".pl-track i");
      const fill = Boolean(bar) && !reduced && !e;
      if (bar && fill) {
        const cur = getComputedStyle(bar).transform;
        bar.style.animation = "none";
        bar.style.transform = cur === "none" ? "scaleX(0)" : cur;
        void bar.offsetWidth;
        bar.style.transition = "transform .25s ease-out";
        bar.style.transform = "scaleX(1)";
      }
      timers.push(window.setTimeout(() => {
        el!.classList.add("leave");
        el!.addEventListener("animationend", (ev) => { if (ev.target === el) finish(); });
        timers.push(window.setTimeout(finish, 800));
      }, fill ? 250 : 0));
    }
    addEventListener("pointerdown", leave, { passive: true });
    addEventListener("keydown", leave);
    addEventListener("wheel", leave, { passive: true });
    addEventListener("touchstart", leave, { passive: true });

    let poll = 0;
    if (reduced) {
      timers.push(window.setTimeout(leave, 300));
    } else {
      poll = window.setInterval(() => {
        const t = performance.now() - base;
        const ready = pathRef.current.replace(/\/+$/, "") === target.current && fontsReady;
        if (t >= 2000 || (ready && t >= 900)) leave();
      }, 60);
    }
    return () => { unbind(); clearInterval(poll); timers.forEach(clearTimeout); };
  }, [variant]);

  return variant ? <PageLoader variant={variant} /> : null;
}
