"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";
import { Moon, Sun } from "@/components/ui/icons";
import { cn } from "@/lib/utils";

type Theme = "deep" | "matte";

/** Matte = light theme (default). Deep = dark charcoal theme. */
const options: { value: Theme; label: string; Icon: typeof Sun }[] = [
  { value: "deep", label: "Deep", Icon: Moon },
  { value: "matte", label: "Matte", Icon: Sun },
];

type ViewTransitionDoc = Document & { startViewTransition?: (cb: () => void) => { ready: Promise<void> } };

/**
 * Builds the keyframes of a watery liquid spreading out from (x, y).
 * Each frame is a polygon whose radius wobbles with a few travelling waves; the wobble is large at the start
 * (splashy fingers) and settles as the liquid fills the screen. All frames have the same number of points,
 * so the browser interpolates smoothly between them.
 */
function liquidFrames(x: number, y: number, w: number, h: number): string[] {
  const maxDist = Math.hypot(Math.max(x, w - x), Math.max(y, h - y));
  const POINTS = 120;
  const FRAMES = 90;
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
      pts.push(`${(x + r * Math.cos(a)).toFixed(1)}px ${(y + r * Math.sin(a)).toFixed(1)}px`);
    }
    frames.push(`polygon(${pts.join(",")})`);
  }
  return frames;
}

/**
 * Sliding two-way switch. Switching theme plays a liquid animation: the new theme spreads over the page like
 * a watery blob from the clicked option (white liquid for Matte, deep charcoal liquid for Deep).
 * Falls back to an instant change if the browser lacks View Transitions or "reduce motion" is on.
 */
export function ThemeToggle() {
  const reduce = useReducedMotion();
  const [theme, setTheme] = useState<Theme>("matte");
  const refs = useRef<Partial<Record<Theme, HTMLButtonElement | null>>>({});

  useEffect(() => {
    try {
      const saved = localStorage.getItem("ft-theme");
      if (saved === "matte" || saved === "deep") setTheme(saved);
      else setTheme((document.documentElement.dataset.theme as Theme) === "deep" ? "deep" : "matte");
    } catch {}
  }, []);

  const apply = useCallback((next: Theme) => {
    document.documentElement.dataset.theme = next;
    setTheme(next);
    try {
      localStorage.setItem("ft-theme", next);
    } catch {}
  }, []);

  const choose = (next: Theme) => {
    if (next === theme) return;
    const doc = document as ViewTransitionDoc;
    if (reduce || !doc.startViewTransition) return apply(next);

    const rect = refs.current[next]?.getBoundingClientRect();
    const x = rect ? rect.left + rect.width / 2 : window.innerWidth / 2;
    const y = rect ? rect.top + rect.height / 2 : 0;
    const frames = liquidFrames(x, y, window.innerWidth, window.innerHeight);

    const transition = doc.startViewTransition(() => apply(next));
    void transition.ready.then(() => {
      document.documentElement.animate(
        { clipPath: frames },
        { duration: 1300, easing: "linear", pseudoElement: "::view-transition-new(root)" },
      );
    });
  };

  return (
    <div
      role="radiogroup"
      aria-label="Theme"
      className="relative hidden items-center rounded-full border border-line bg-page p-1 shadow-[inset_0_1px_2px_rgb(0_0_0/0.06)] lg:flex"
    >
      {options.map(({ value, label, Icon }) => {
        const active = theme === value;
        return (
          <button
            key={value}
            ref={(el) => {
              refs.current[value] = el;
            }}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => choose(value)}
            className={cn(
              "relative z-10 flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors duration-300",
              active ? "text-white" : "text-muted hover:text-ink",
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
          </button>
        );
      })}
    </div>
  );
}
