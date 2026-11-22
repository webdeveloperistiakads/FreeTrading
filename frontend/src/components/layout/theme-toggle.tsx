"use client";

import { useEffect, useState } from "react";
import { Sun } from "@/components/ui/icons";
import { cn } from "@/lib/utils";

type Theme = "deep" | "matte";

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("deep");

  useEffect(() => {
    try {
      const saved = localStorage.getItem("ft-theme");
      if (saved === "matte" || saved === "deep") setTheme(saved);
    } catch {}
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("ft-theme", theme);
    } catch {}
  }, [theme]);

  return (
    <div className="hidden items-center gap-1.5 lg:flex">
      <Sun size={20} className="text-muted" aria-hidden="true" />
      <div role="radiogroup" aria-label="Theme" className="flex rounded-full border border-line p-0.5 text-xs font-semibold">
        {(["deep", "matte"] as const).map((v) => (
          <button
            key={v}
            type="button"
            role="radio"
            aria-checked={theme === v}
            onClick={() => setTheme(v)}
            className={cn("rounded-full px-3 py-1 capitalize", theme === v ? "bg-ink text-white" : "text-muted hover:text-ink")}
          >
            {v}
          </button>
        ))}
      </div>
    </div>
  );
}
