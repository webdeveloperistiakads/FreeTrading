"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";
import { Moon, Sun } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import { LiquidButton } from "@/components/ui/LiquidButton";

type Theme = "deep" | "matte";

/** Matte = light theme (default). Deep = dark charcoal theme. */
const options: { value: Theme; label: string; Icon: typeof Sun }[] = [
  { value: "deep", label: "Deep", Icon: Moon },
  { value: "matte", label: "Matte", Icon: Sun },
];

type ViewTransitionDoc = Document & {
  startViewTransition?: (cb: () => void) => { ready: Promise<void>; finished: Promise<void> };
};

const POINTS = 72;
const FRAMES = 60;
const DURATION = 1100;

/**
 * Keyframes of a watery liquid spreading out from (x, y).
 * Each frame is a polygon whose radius wobbles with a few travelling waves: big, splashy fingers at the start,
 * settling as the liquid fills the screen. Every frame has the same number of points so the browser
 * interpolates smoothly. Cached per origin and viewport, so repeat switches cost nothing to prepare.
 */
const cache = new Map<string, string[]>();
function liquidFrames(x: number, y: number, w: number, h: number): string[] {
  const key = `${Math.round(x)}|${Math.round(y)}|${w}|${h}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const maxDist = Math.hypot(Math.max(x, w - x), Math.max(y, h - y));
  const frames: string[] = [];
  for (let f = 0; f <= FRAMES; f++) {
    const t = f / FRAMES;
    const eased = 1 - Math.pow(1 - t, 3); // fast start, soft landing
    const radius = maxDist * 1.28 * eased;
    const amp = 0.34 * Math.pow(1 - t, 1.25) + 0.035;
    const pts: string[] = [];
    for (let i = 0; i < POINTS; i++) {
      const a = (i / POINTS) * Math.PI * 2;
      const wobble =
        0.5 * Math.sin(3 * a + 5.5 * t + 1.3) +
        0.3 * Math.sin(5 * a - 8 * t + 0.4) +
        0.2 * Math.sin(8 * a + 10 * t + 2.1) +
        0.12 * Math.sin(13 * a - 12 * t);
      const r = radius * (1 + amp * wobble);
      pts.push(`${(x + r * Math.cos(a)).toFixed(0)}px ${(y + r * Math.sin(a)).toFixed(0)}px`);
    }
    frames.push(`polygon(${pts.join(",")})`);
  }
  cache.set(key, frames);
  return frames;
}

/**
 * Sliding two-way switch. Switching theme plays a liquid animation: the new theme spreads over the page like
 * a watery blob from the clicked option (white liquid for Matte, deep charcoal liquid for Deep).
 *
 * Smoothness notes:
 *  - the frames are prepared before the click is handled (on hover/focus), so the click itself does almost no work;
 *  - while the liquid plays, html[data-theme-switching] switches off every other CSS transition and lets the page
 *    snapshot include <main>, so each frame goes to the animation;
 *  - React state (the sliding thumb) is updated only once the animation has started, not in the same frame as the
 *    page snapshot.
 * Falls back to an instant change if View Transitions are missing or "reduce motion" is on.
 */
export function ThemeToggle() {
  const reduce = useReducedMotion();
  const [theme, setTheme] = useState<Theme>("matte");
  const refs = useRef<Partial<Record<Theme, HTMLButtonElement | null>>>({});
  const run = useRef(0);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("ft-theme");
      if (saved === "matte" || saved === "deep") setTheme(saved);
      else setTheme(document.documentElement.dataset.theme === "deep" ? "deep" : "matte");
    } catch {}
  }, []);

  const persist = useCallback((next: Theme) => {
    try {
      localStorage.setItem("ft-theme", next);
    } catch {}
  }, []);

  // The account menu asks for a theme change through an event, so it gets the same liquid animation and this toggle stays in sync.
  const override = useRef<{ x: number; y: number } | null>(null);
  const origin = (next: Theme) => {
    if (override.current) return override.current;
    const rect = refs.current[next]?.getBoundingClientRect();
    return { x: rect ? rect.left + rect.width / 2 : window.innerWidth / 2, y: rect ? rect.top + rect.height / 2 : 0 };
  };

  // Warm up while the pointer is still travelling to the button: build the keyframes, and (once) run an invisible
  // no-op view transition so the browser has already set up its snapshot machinery when the real click arrives.
  const warmed = useRef(false);
  const prepare = (next: Theme) => {
    if (next === theme || reduce) return;
    const { x, y } = origin(next);
    liquidFrames(x, y, window.innerWidth, window.innerHeight);
    const doc = document as ViewTransitionDoc;
    if (!warmed.current && doc.startViewTransition) {
      warmed.current = true;
      doc.startViewTransition(() => {});
    }
  };

  const choose = (next: Theme) => {
    if (next === theme) return;
    const root = document.documentElement;
    const doc = document as ViewTransitionDoc;
    if (reduce || !doc.startViewTransition) {
      root.dataset.theme = next;
      setTheme(next);
      persist(next);
      return;
    }

    const { x, y } = origin(next);
    const frames = liquidFrames(x, y, window.innerWidth, window.innerHeight);
    const id = ++run.current;

    root.setAttribute("data-theme-switching", "");
    // The callback only flips the attribute: the cheapest possible work inside the capture step.
    const transition = doc.startViewTransition(() => {
      root.dataset.theme = next;
    });

    transition.ready
      .then(() => {
        root.animate({ clipPath: frames }, { duration: DURATION, easing: "linear", pseudoElement: "::view-transition-new(root)" });
        setTheme(next);
        persist(next);
      })
      .catch(() => {
        root.dataset.theme = next;
        setTheme(next);
        persist(next);
      });
    void transition.finished.finally(() => {
      if (run.current === id) root.removeAttribute("data-theme-switching");
    });
  };

  const chooseRef = useRef(choose);
  chooseRef.current = choose;
  useEffect(() => {
    const onRequest = (e: Event) => {
      const d = (e as CustomEvent<{ theme: Theme; x?: number; y?: number }>).detail;
      override.current = d.x !== undefined && d.y !== undefined ? { x: d.x, y: d.y } : null;
      chooseRef.current(d.theme);
      override.current = null;
    };
    window.addEventListener("ft-theme-request", onRequest);
    return () => window.removeEventListener("ft-theme-request", onRequest);
  }, []);

  return (
    <div
      role="radiogroup"
      aria-label="Theme"
      className="relative hidden items-center rounded-full border border-line bg-page p-1 shadow-[inset_0_1px_2px_rgb(0_0_0/0.06)] lg:flex"
    >
      {options.map(({ value, label, Icon }) => {
        const active = theme === value;
        return (
          <LiquidButton
            key={value}
            ref={(el) => {
              refs.current[value] = el;
            }}
            type="button"
            variant="soft"
            bare
            size="none"
            role="radio"
            aria-checked={active}
            onClick={() => choose(value)}
            onPointerEnter={() => prepare(value)}
            onFocus={() => prepare(value)}
            className={cn(
              "relative z-10 gap-1.5 rounded-full px-3 py-1.5 text-xs",
              active ? "[--text:#fff] [--water:var(--brand)] [--on-water:#fff]" : "[--text:var(--muted)]",
            )}
          >
            {active && (
              <motion.span
                layoutId="theme-thumb"
                className="absolute inset-0 -z-10 rounded-full bg-gradient-to-b from-strong to-slate-deep shadow-[0_4px_12px_-3px_rgb(0_0_0/0.45)] ring-1 ring-white/10"
                transition={{ type: "spring", stiffness: 420, damping: 32 }}
              />
            )}
            <motion.span
              key={`${value}-${active}`}
              initial={active && !reduce ? { rotate: -90, scale: 0.4, opacity: 0 } : false}
              animate={{ rotate: 0, scale: 1, opacity: 1 }}
              transition={{ type: "spring", stiffness: 300, damping: 18 }}
              className="flex"
            >
              <Icon size={16} weight={active ? "fill" : "regular"} className={active ? "text-brand" : undefined} aria-hidden="true" />
            </motion.span>
            {label}
          </LiquidButton>
        );
      })}
    </div>
  );
}
