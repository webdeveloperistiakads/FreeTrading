"use client";

import gsap from "gsap";
import { MotionPathPlugin } from "gsap/MotionPathPlugin";
import { useCallback, useEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import type { PaperHandle } from "@/components/ai/PaperTransition";

gsap.registerPlugin(MotionPathPlugin);

/**
 * idle -> firing -> unfolding -> open -> crumpling -> returning -> idle
 *  firing     launcher squashes, icon is fired at the screen centre
 *  unfolding  the crumpled paper ball opens out into the modal
 *  open       the real DOM modal is shown
 *  crumpling  the modal crumples into a ball
 *  returning  the ball is fired back into the launcher
 */
export type AiPhase = "idle" | "firing" | "unfolding" | "open" | "crumpling" | "returning";

export interface ModalRect {
  left: number;
  top: number;
  width: number;
  height: number;
  radius: number;
  /** Full-screen layout: the whole animation runs 25% faster. */
  mobile: boolean;
}

/** 440x660 (max 90vh), centred, radius 24. On phones: full screen. */
export function modalRect(): ModalRect {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  if (vw < 640) return { left: 0, top: 0, width: vw, height: vh, radius: 0, mobile: true };
  const width = Math.min(440, vw - 32);
  const height = Math.min(660, Math.round(vh * 0.9));
  return { left: Math.round((vw - width) / 2), top: Math.round((vh - height) / 2), width, height, radius: 24, mobile: false };
}

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let webglCache: boolean | null = null;
/** WebGL available and not a low-end phone: otherwise a CSS version of the animation is used. */
function canUseWebGL(): boolean {
  if (webglCache !== null) return webglCache;
  try {
    const c = document.createElement("canvas");
    const ok = !!(c.getContext("webgl2") || c.getContext("webgl"));
    const nav = navigator as Navigator & { deviceMemory?: number };
    const lowEnd = window.innerWidth < 640 && ((nav.hardwareConcurrency ?? 8) <= 2 || (nav.deviceMemory ?? 8) <= 2);
    webglCache = ok && !lowEnd;
  } catch {
    webglCache = false;
  }
  return webglCache;
}

/** Resolve when a tween finishes (GSAP tweens are thenable, so we avoid awaiting them directly). */
const run = (tween: gsap.core.Animation) => new Promise<void>((resolve) => tween.eventCallback("onComplete", () => resolve()));

const wait = (seconds: number) => new Promise<void>((resolve) => void gsap.delayedCall(seconds, resolve));

const DIAMOND = "polygon(50% 6%, 94% 50%, 50% 94%, 6% 50%)";
const FULL = "polygon(0% 0%, 100% 0%, 100% 100%, 0% 100%)";

interface Refs {
  anchorRef: RefObject<HTMLDivElement | null>;
  launcherRef: RefObject<HTMLDivElement | null>;
  iconRef: RefObject<HTMLSpanElement | null>;
  puffRef: RefObject<HTMLSpanElement | null>;
  modalRef: RefObject<HTMLDivElement | null>;
  backdropRef: RefObject<HTMLDivElement | null>;
  paperRef: RefObject<PaperHandle | null>;
}

export function useAiChatAnimation({ anchorRef, launcherRef, iconRef, puffRef, modalRef, backdropRef, paperRef }: Refs) {
  const [phase, setPhase] = useState<AiPhase>("idle");
  const phaseRef = useRef<AiPhase>("idle");
  const rectRef = useRef<ModalRect | null>(null);
  const fontCss = useRef<string | undefined>(undefined);
  const flyEls = useRef<HTMLElement[]>([]);
  // Snapshot cache: the modal's PNG, keyed by theme + size so a stale picture is never used.
  const cache = useRef<{ png: string; key: string } | null>(null);
  const fresh = useRef(false); // true while the cached PNG still matches what the open modal shows
  const preparedKey = useRef<string | null>(null);
  const primeP = useRef<Promise<boolean> | null>(null);
  const disposeTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const go = useCallback((p: AiPhase) => {
    phaseRef.current = p;
    setPhase(p);
  }, []);

  /* ------------------------------------------------------------------ helpers */

  const place = useCallback(
    (visible: boolean) => {
      const modal = modalRef.current;
      const r = rectRef.current;
      if (!modal || !r) return;
      gsap.set(modal, {
        left: visible ? r.left : -10000,
        top: r.top,
        width: r.width,
        height: r.height,
        borderRadius: r.radius,
        x: 0,
        y: 0,
        opacity: 1,
        scale: 1,
        rotationX: 0,
        rotationY: 0,
        clipPath: "none",
      });
    },
    [modalRef],
  );

  const lockScroll = useCallback((on: boolean) => {
    const root = document.documentElement;
    if (on) {
      const gutter = window.innerWidth - root.clientWidth;
      root.style.overflow = "hidden";
      if (gutter > 0) document.body.style.paddingRight = `${gutter}px`;
    } else {
      root.style.overflow = "";
      document.body.style.paddingRight = "";
    }
  }, []);

  /**
   * Snapshot of the modal as a PNG.
   * html-to-image only renders an element correctly when it sits at the top-left of the page, and its style override does
   * not move a parked (off-screen) element. So a throw-away CLONE is placed at (0, 0) inside an invisible wrapper
   * (opacity 0 on the wrapper does not change the clone's own computed style) and that clone is captured.
   */
  const capture = useCallback(async (): Promise<string | null> => {
    const node = modalRef.current;
    if (!node) return null;
    const host = document.createElement("div");
    host.setAttribute("aria-hidden", "true");
    host.style.cssText = "position:fixed;left:0;top:0;width:0;height:0;opacity:0;pointer-events:none;z-index:-1";
    const clone = node.cloneNode(true) as HTMLElement;
    clone.removeAttribute("inert");
    clone.removeAttribute("role"); // a second dialog must not exist, even for a moment
    clone.style.left = "0px";
    clone.style.top = "0px";
    clone.style.transform = "none";
    clone.style.opacity = "1";
    // The water of the liquid buttons is hidden at rest; leaving it out keeps the snapshot small and quick.
    clone.querySelectorAll(".liquid-clip, .ripple-layer").forEach((n) => n.remove());
    host.appendChild(clone);
    document.body.appendChild(host);
    try {
      const { toPng, getFontEmbedCSS } = await import("html-to-image");
      fontCss.current ??= await getFontEmbedCSS(clone);
      return await toPng(clone, {
        pixelRatio: Math.min(2, window.devicePixelRatio || 1),
        cacheBust: false,
        fontEmbedCSS: fontCss.current,
      });
    } catch {
      return null;
    } finally {
      host.remove();
    }
  }, [modalRef]);

  const snapKey = (r: ModalRect) => `${document.documentElement.dataset.theme}|${r.width}x${r.height}`;

  /**
   * Do the heavy work BEFORE the click: take the modal snapshot and build the paper scene off-screen (texture upload,
   * shader compile). Called when the pointer reaches the launcher, so the animation itself never stalls the main thread.
   * Idempotent: a second call returns the one already running.
   */
  const prime = useCallback((fromOpen = false): Promise<boolean> => {
    const paper = paperRef.current;
    if (!paper || !canUseWebGL() || (!fromOpen && phaseRef.current !== "idle")) return Promise.resolve(false);
    if (primeP.current) return primeP.current;
    const p = (async () => {
      try {
        const rect = modalRect();
        rectRef.current = rect;
        place(false);
        const key = snapKey(rect);
        if (preparedKey.current === key && paper.isPrepared()) return true;
        if (cache.current?.key !== key) {
          const png = await capture();
          if (!png) return false;
          cache.current = { png, key };
        }
        await paper.prepare({ rect, snapshot: cache.current.png, crumple: 1 });
        preparedKey.current = key;
        // never clicked? free the WebGL context after a while
        clearTimeout(disposeTimer.current);
        disposeTimer.current = setTimeout(() => {
          if (phaseRef.current === "idle") {
            paper.end();
            preparedKey.current = null;
          }
        }, 10000);
        return true;
      } catch {
        return false;
      } finally {
        primeP.current = null;
      }
    })();
    primeP.current = p;
    return p;
  }, [capture, paperRef, place]);

  const launcherCenter = useCallback(() => {
    const r = anchorRef.current?.getBoundingClientRect();
    return r ? { x: r.left + r.width / 2, y: r.top + r.height / 2 } : { x: window.innerWidth - 44, y: window.innerHeight - 44 };
  }, [anchorRef]);

  const spawnTrail = useCallback((x: number, y: number) => {
    const g = document.createElement("div");
    g.style.cssText = "position:fixed;left:0;top:0;width:28px;height:28px;border-radius:50%;background:var(--brand);z-index:94;pointer-events:none;opacity:.45";
    document.body.appendChild(g);
    flyEls.current.push(g);
    gsap.set(g, { x: x - 14, y: y - 14 });
    gsap.to(g, { opacity: 0, scale: 0.3, duration: 0.25, ease: "power1.out", onComplete: () => g.remove() });
  }, []);

  const focusInput = useCallback(() => {
    // two frames: React must first remove "inert" from the modal, otherwise focus() is ignored
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        const modal = modalRef.current;
        const input = modal?.querySelector<HTMLInputElement>('input[aria-label="Message"]');
        (input ?? modal?.querySelector<HTMLElement>("[data-ai-close]"))?.focus({ preventScroll: true });
      }),
    );
  }, [modalRef]);

  const finishClosed = useCallback(
    (resetLauncher: boolean) => {
    place(false);
    gsap.set(backdropRef.current, { display: "none", opacity: 0 });
    // after the ball flight the launcher is already bouncing back in; only the reduced-motion path resets it here
    if (resetLauncher) gsap.set(launcherRef.current, { opacity: 1, scale: 1, x: 0, y: 0 });
    lockScroll(false);
    go("idle");
    anchorRef.current?.querySelector("button")?.focus({ preventScroll: true });
    },
    [anchorRef, backdropRef, go, launcherRef, lockScroll, place],
  );

  /* ------------------------------------------------------------------ OPEN */

  const open = useCallback(async () => {
    if (phaseRef.current !== "idle") return;
    const modal = modalRef.current;
    const launcher = launcherRef.current;
    const backdrop = backdropRef.current;
    const paper = paperRef.current;
    if (!modal || !launcher || !backdrop) return;

    rectRef.current = modalRect();
    const rect = rectRef.current;
    place(false);
    lockScroll(true);
    go("firing");
    gsap.set(backdrop, { display: "block", opacity: 0 });

    // Reduced motion: no flight, no crumple, 150ms fade.
    if (reducedMotion()) {
      place(true);
      gsap.set(modal, { opacity: 0 });
      gsap.set(launcher, { opacity: 0 });
      gsap.to(backdrop, { opacity: 1, duration: 0.15 });
      await run(gsap.to(modal, { opacity: 1, duration: 0.15 }));
      go("open");
      focusInput();
      return;
    }

    const speed = rect.mobile ? 1.25 : 1;
    const T = (s: number) => s / speed;
    const useGl = canUseWebGL();
    paper?.preload();

    // The snapshot and the paper scene are normally ready already (primed on hover); otherwise they are built now.
    clearTimeout(disposeTimer.current);
    const paperReady: Promise<boolean> = useGl && paper ? prime(true) : Promise.resolve(false);

    // 1. The page behind dims while the launcher squashes (scale 0.9, 80ms).
    gsap.to(backdrop, { opacity: 1, duration: T(0.4), ease: "power1.out" });
    await run(gsap.to(launcher, { scale: 0.9, duration: T(0.08), ease: "power1.out" }));

    // 2. CANNON SHOT (350ms): the icon is fired along a curved arc to the centre, spinning one full turn.
    const from = launcherCenter();
    const to = { x: window.innerWidth / 2, y: window.innerHeight / 2 };
    const src = iconRef.current?.querySelector("img")?.currentSrc || "/brand/favicon.png";
    const fly = document.createElement("div");
    fly.style.cssText = "position:fixed;left:0;top:0;width:56px;height:56px;z-index:95;pointer-events:none;will-change:transform";
    fly.innerHTML = `<img src="${src}" alt="" style="width:100%;height:100%;border-radius:50%;display:block" />`;
    document.body.appendChild(fly);
    flyEls.current.push(fly);
    gsap.set(fly, { x: from.x, y: from.y, xPercent: -50, yPercent: -50, scale: 1, rotation: 0 });

    // recoil (6px down-right, then it springs back), then it hides while the chat is open
    gsap
      .timeline()
      .to(launcher, { x: 6, y: 6, scale: 1, duration: T(0.06), ease: "power2.out" })
      .to(launcher, { x: 0, y: 0, duration: T(0.4), ease: "elastic.out(1, 0.35)" }, ">")
      .to(launcher, { opacity: 0, scale: 0.7, duration: T(0.2) }, 0.18);
    // the orange ring "puff"
    gsap.fromTo(puffRef.current, { scale: 0.7, opacity: 0.9 }, { scale: 2.3, opacity: 0, duration: T(0.45), ease: "power2.out" });

    let lastTrail = 0;
    const arcPeak = { x: (from.x + to.x) / 2 - 90, y: Math.min(from.y, to.y) - 150 };
    await run(
      gsap.to(fly, {
        motionPath: { path: [{ x: from.x, y: from.y }, arcPeak, { x: to.x, y: to.y }], curviness: 1.2 },
        rotation: 360,
        scale: 1.4,
        duration: T(0.35),
        ease: "power2.out",
        onUpdate() {
          const now = performance.now();
          if (now - lastTrail < 38) return;
          lastTrail = now;
          spawnTrail(gsap.getProperty(fly, "x") as number, gsap.getProperty(fly, "y") as number);
        },
      }),
    );

    // 3. IMPACT (100ms): the icon squashes and becomes a crumpled paper ball.
    gsap.set(modal, { left: -10000 });
    // never wait more than 0.8s for the paper: after that the CSS unfold is used instead
    const gl = useGl && (await Promise.race([paperReady, wait(0.8).then(() => false)]));
    go("unfolding");
    if (gl && paper) {
      paper.show();
      fly.remove();
      const squash = { sx: 1.35, sy: 0.7 };
      paper.setSquash(squash.sx, squash.sy);
      await run(
        gsap.to(squash, {
          sx: 1,
          sy: 1,
          duration: T(0.1),
          ease: "power2.out",
          onUpdate: () => paper.setSquash(squash.sx, squash.sy),
        }),
      );

      // 4. PAPER UNFOLD (450ms): creases relax, corners open last, ends perfectly flat.
      const k = { c: 1 };
      await run(
        gsap.to(k, {
          c: 0,
          duration: T(0.45),
          ease: "power3.out",
          onUpdate: () => paper.setCrumple(k.c),
        }),
      );

      // 5. Pixel-perfect swap to the real modal, then the canvas fades away and the input gets focus.
      place(true);
      go("open");
      const fade = { o: 1 };
      await run(gsap.to(fade, { o: 0, duration: T(0.15), onUpdate: () => paper.setOpacity(fade.o) }));
      paper.end();
      preparedKey.current = null;
      fresh.current = true; // the cached PNG is exactly what is on screen now
      focusInput();
    } else {
      // CSS fallback: perspective unfold with clip-path corners opening and a paper texture fading out.
      fly.remove();
      paper?.end();
      preparedKey.current = null;
      await cssUnfold(modal, rect, T, place);
      go("open");
      focusInput();
    }
  }, [backdropRef, focusInput, go, iconRef, launcherCenter, launcherRef, lockScroll, modalRef, paperRef, place, prime, puffRef, spawnTrail]);

  /* ------------------------------------------------------------------ CLOSE */

  const close = useCallback(async () => {
    if (phaseRef.current !== "open") return;
    const modal = modalRef.current;
    const launcher = launcherRef.current;
    const backdrop = backdropRef.current;
    const paper = paperRef.current;
    const rect = rectRef.current;
    if (!modal || !launcher || !backdrop || !rect) return;
    go("crumpling");

    if (reducedMotion()) {
      gsap.to(backdrop, { opacity: 0, duration: 0.15 });
      await run(gsap.to(modal, { opacity: 0, duration: 0.15 }));
      finishClosed(true);
      return;
    }

    const speed = rect.mobile ? 1.25 : 1;
    const T = (s: number) => s / speed;
    const to = launcherCenter();
    const center = { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
    const peak = { x: (center.x + to.x) / 2 - 80, y: Math.min(center.y, to.y) - 130 };

    // The crumple must show the current chat: the cached snapshot is used if nothing changed, otherwise it is re-captured.
    const key = snapKey(rect);
    let snap: string | null = null;
    if (canUseWebGL() && paper) {
      snap = fresh.current && cache.current?.key === key ? cache.current.png : await capture();
      if (snap) cache.current = { png: snap, key };
    }
    let usedGl = false;
    if (snap && paper) {
      try {
        await paper.prepare({ rect, snapshot: snap, crumple: 0 });
        paper.show();
        usedGl = true;
      } catch {
        usedGl = false;
      }
    }

    if (usedGl && paper) {
      place(false); // the canvas now shows the identical flat picture, so the DOM modal can be parked

      // 1. content fades out (120ms)
      const f = { v: 0 };
      await run(gsap.to(f, { v: 0.92, duration: T(0.12), ease: "none", onUpdate: () => paper.setFade(f.v) }));

      // 2. the modal crumples into a ball (400ms): corners fold in first, creases sharpen
      const k = { c: 0 };
      await run(gsap.to(k, { c: 1, duration: T(0.4), ease: "power3.in", onUpdate: () => paper.setCrumple(k.c) }));

      // 3. the ball is fired back on an arc into the launcher (300ms); the backdrop fades out
      go("returning");
      gsap.to(backdrop, { opacity: 0, duration: T(0.35), ease: "power1.in" });
      const ball = { x: center.x, y: center.y, s: 1 };
      await run(
        gsap.to(ball, {
          motionPath: { path: [{ x: center.x, y: center.y }, peak, { x: to.x, y: to.y }], curviness: 1.2 },
          s: 0.55,
          duration: T(0.3),
          ease: "power2.in",
          onUpdate: () => paper.moveTo(ball.x, ball.y, ball.s),
        }),
      );
      paper.end();
    } else {
      // CSS fallback: crumple the modal itself, then fly it back.
      await cssCrumple(modal, rect, to, center, backdrop, T, (v) => (phaseRef.current !== "returning" ? go(v) : undefined));
    }

    // the launcher catches the ball with a small bounce
    gsap.set(launcher, { opacity: 1, x: 0, y: 0, scale: 0.7 });
    gsap.to(launcher, { scale: 1, duration: T(0.55), ease: "elastic.out(1, 0.4)" });
    finishClosed(false);
  }, [backdropRef, capture, finishClosed, go, launcherCenter, launcherRef, modalRef, paperRef, place]);

  /* ------------------------------------------------------------------ other interactions */

  /** Clicking the dark backdrop does NOT close the chat: the modal just nudges to hint at the X. */
  const nudge = useCallback(() => {
    const modal = modalRef.current;
    if (phaseRef.current !== "open" || !modal) return;
    gsap.fromTo(modal, { x: 0 }, { keyframes: { x: [-4, 4, -3, 3, 0] }, duration: 0.28, ease: "power1.inOut", overwrite: "auto" });
  }, [modalRef]);

  /** Start downloading three.js and the snapshot library before the click (hover, focus, touch). */
  const warm = useCallback(() => {
    if (reducedMotion()) return;
    paperRef.current?.preload();
    void import("html-to-image").then(() => prime()).catch(() => undefined);
  }, [paperRef, prime]);

  // While the chat is open, re-capture its snapshot a moment after anything inside changes, so Close can start at once.
  useEffect(() => {
    const modal = modalRef.current;
    if (phase !== "open" || !modal) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const observer = new MutationObserver((records) => {
      // The click ripple of a liquid button comes and goes inside .ripple-layer; it is not a content change.
      const real = records.some((r) => !(r.target instanceof Element ? r.target : r.target.parentElement)?.closest(".ripple-layer"));
      if (!real) return;
      fresh.current = false;
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const png = await capture();
        if (png && phaseRef.current === "open" && rectRef.current) {
          cache.current = { png, key: snapKey(rectRef.current) };
          fresh.current = true;
        }
      }, 350);
    });
    // Only real content changes count. GSAP's own inline-style changes on the modal (the backdrop nudge) must not.
    observer.observe(modal, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["class", "src", "aria-selected", "aria-pressed", "aria-checked"] });
    return () => {
      observer.disconnect();
      clearTimeout(timer);
    };
  }, [phase, capture, modalRef]);

  // Focus trap: while the chat is open, focus can never leave it (Tab, clicks on the page behind, programmatic focus).
  useEffect(() => {
    const modal = modalRef.current;
    if (phase !== "open" || !modal) return;
    const onFocusIn = (e: FocusEvent) => {
      if (modal.contains(e.target as Node)) return;
      const first = modal.querySelector<HTMLElement>('input, button:not([disabled]), [href]');
      first?.focus({ preventScroll: true });
    };
    document.addEventListener("focusin", onFocusIn);
    return () => document.removeEventListener("focusin", onFocusIn);
  }, [phase, modalRef]);

  // Esc closes (keyboard users). Only the X button or Esc close it, never the backdrop.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && phaseRef.current === "open") {
        e.preventDefault();
        void close();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [close]);

  // Keep the modal centred if the window is resized while it is open.
  useEffect(() => {
    const onResize = () => {
      if (phaseRef.current !== "open") return;
      rectRef.current = modalRect();
      place(true);
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [place]);

  // Park the modal off-screen on mount; clean up everything on unmount.
  useEffect(() => {
    rectRef.current = modalRect();
    place(false);
    const els = flyEls.current;
    const targets = [modalRef.current, launcherRef.current, backdropRef.current, puffRef.current];
    const paper = paperRef.current;
    return () => {
      gsap.killTweensOf(targets);
      els.forEach((el) => el.remove());
      lockScroll(false);
      paper?.end();
    };
  }, [backdropRef, launcherRef, lockScroll, modalRef, paperRef, place, puffRef]);

  return { phase, open, close, nudge, warm, isOpen: phase === "open" };
}

/* ====================================================================== CSS fallbacks */

/** No WebGL: the modal unfolds with a 3D tilt, corners opening via clip-path, and a paper texture fading out. */
async function cssUnfold(modal: HTMLElement, rect: ModalRect, T: (s: number) => number, place: (visible: boolean) => void) {
  const overlay = modal.querySelector<HTMLElement>("[data-paper-overlay]");
  place(true);
  gsap.set(modal, { transformPerspective: 900, transformOrigin: "50% 50%" });
  if (overlay) gsap.fromTo(overlay, { opacity: 0.9 }, { opacity: 0, duration: T(0.45), ease: "power2.out" });
  await run(
    gsap.fromTo(
      modal,
      { rotationX: 70, rotationY: -18, scale: 0.3, opacity: 0, clipPath: DIAMOND, borderRadius: rect.radius },
      { rotationX: 0, rotationY: 0, scale: 1, opacity: 1, clipPath: FULL, duration: T(0.45), ease: "power3.out" },
    ),
  );
  gsap.set(modal, { clearProps: "transform,clipPath" });
}

/** No WebGL: the modal folds its corners in, shrinks to a ball and flies back into the launcher. */
async function cssCrumple(
  modal: HTMLElement,
  rect: ModalRect,
  to: { x: number; y: number },
  center: { x: number; y: number },
  backdrop: HTMLElement,
  T: (s: number) => number,
  setPhase: (p: AiPhase) => void,
) {
  const overlay = modal.querySelector<HTMLElement>("[data-paper-overlay]");
  gsap.set(modal, { transformPerspective: 900, transformOrigin: "50% 50%" });
  if (overlay) gsap.to(overlay, { opacity: 0.9, duration: T(0.4), ease: "power2.in" });
  await run(gsap.to(modal, { rotationX: 60, rotationY: 20, scale: 0.16, clipPath: DIAMOND, duration: T(0.4), ease: "power3.in" }));
  setPhase("returning");
  gsap.to(backdrop, { opacity: 0, duration: T(0.35) });
  await run(gsap.to(modal, { x: to.x - center.x, y: to.y - center.y, scale: 0.08, opacity: 0.4, duration: T(0.3), ease: "power2.in" }));
  void rect;
  gsap.set(modal, { clearProps: "transform,clipPath,opacity" });
}
