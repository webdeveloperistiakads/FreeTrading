"use client";

import { useCallback, useEffect, useState } from "react";
import { useTheme } from "next-themes";
import { useToast } from "@/components/ui/overlays";
import { revealTheme, type ThemeChoice } from "@/lib/theme/revealTheme";

export type Choice = ThemeChoice;

/** Centre of an element, used as the origin of the spreading reveal. */
export const centerOf = (el?: Element | null) => {
  const r = el?.getBoundingClientRect();
  return r ? { x: r.left + r.width / 2, y: r.top + r.height / 2 } : undefined;
};

/** The one place that changes the theme: spreading reveal (or a colour fade), then a small toast. */
export function useThemeChoice() {
  const { theme, resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  const choice: Choice = theme === "light" || theme === "dark" ? theme : "system";
  const resolved: "light" | "dark" = resolvedTheme === "light" ? "light" : "dark";

  /** origin: where the circle starts. Default is the switch in the header, else the top right corner. */
  const apply = useCallback((next: Choice, opts: { x?: number; y?: number; toast?: boolean } = {}) => {
    const o = opts.x !== undefined && opts.y !== undefined ? { x: opts.x, y: opts.y } : centerOf(document.querySelector(".ts")) ?? { x: innerWidth, y: 0 };
    revealTheme(next, o.x, o.y, setTheme);
    if (opts.toast !== false) {
      const shown = next === "system" ? (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark") : next;
      useToast.getState().pushRich({ title: next === "system" ? `Auto on (using ${shown === "dark" ? "Dark" : "Light"})` : shown === "dark" ? "Dark mode on" : "Light mode on", duration: 1600 });
    }
  }, [setTheme]);

  const toggle = useCallback((origin?: Element | null) => apply(resolved === "dark" ? "light" : "dark", centerOf(origin)), [apply, resolved]);

  return { mounted, choice, resolved, apply, toggle };
}

/** Mount once (ThemeProvider): when the device setting changes while on Auto, the new theme spreads from the top right. */
export function useSystemFollow() {
  const { theme, setTheme } = useTheme();
  useEffect(() => {
    if (theme !== "system") return;
    const mq = matchMedia("(prefers-color-scheme: light)");
    const on = () => revealTheme("system", innerWidth, 0, setTheme);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [theme, setTheme]);
}
