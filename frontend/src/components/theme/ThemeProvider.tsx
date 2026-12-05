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
 * next-themes keeps html[data-theme] at "light" or "dark". The saved choice in
 * localStorage "freya-theme" is "light", "dark" or "system" (Auto). Before the first paint the theme is set (no
 * flash), and old values "deep" and "matte" are migrated, by config/boot-script.ts; the library's own inline
 * script is switched off, so that the site has one inline script with a fixed text (the admin's CSP allows it).
 */
export function ThemeProvider({ children }: { children: React.ReactNode }) {
  return (
    <NextThemes attribute="data-theme" themes={["light", "dark"]} defaultTheme="dark" enableSystem storageKey="freya-theme" disableTransitionOnChange={false} scriptProps={{ type: "text/plain" }}>
      <ThemeShortcut />
      {children}
    </NextThemes>
  );
}
