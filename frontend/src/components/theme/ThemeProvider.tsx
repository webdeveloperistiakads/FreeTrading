"use client";

import { useEffect } from "react";
import { ThemeProvider as NextThemes } from "next-themes";
import { useSystemFollow, useThemeChoice } from "./useThemeChoice";

/** Shift + D flips Light and Dark anywhere on the site (ignored while typing). */
function ThemeShortcut() {
  const { apply, resolved } = useThemeChoice();
  useSystemFollow();
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!e.shiftKey || e.ctrlKey || e.metaKey || e.altKey || e.key.toLowerCase() !== "d") return;
      const el = e.target as HTMLElement | null;
      if (el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName))) return;
      e.preventDefault();
      apply(resolved === "dark" ? "light" : "dark");
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [apply, resolved]);
  return null;
}

/**
 * next-themes: sets html[data-theme] to "light" or "dark" before first paint (no flash). The saved choice in
 * localStorage "freya-theme" is "light", "dark" or "system" (Auto). Old values "deep" and "matte" are migrated in
 * the inline script in app/layout.tsx, which runs before this provider reads the key.
 */
export function ThemeProvider({ children }: { children: React.ReactNode }) {
  return (
    <NextThemes attribute="data-theme" themes={["light", "dark"]} defaultTheme="dark" enableSystem storageKey="freya-theme" disableTransitionOnChange={false}>
      <ThemeShortcut />
      {children}
    </NextThemes>
  );
}
