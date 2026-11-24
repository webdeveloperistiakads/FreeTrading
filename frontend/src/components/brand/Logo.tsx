import { cn } from "@/lib/utils";

const MARK = { sm: 28, md: 30, lg: 46 } as const;
const WORD = { sm: 17, md: 18, lg: 19 } as const;

/** The Freya mark as inline SVG (also what the invoice PDF draws, so it stays sharp everywhere). */
export function LogoMark({ size = 30, className }: { size?: number | string; className?: string }) {
  return (
    <svg viewBox="0 0 100 100" width={size} height={size} className={className} aria-hidden="true" focusable="false">
      <circle cx="50" cy="50" r="47" fill="#3A3D42" />
      <ellipse cx="50" cy="50" rx="47" ry="39" transform="rotate(-25 50 50)" fill="#F86B1B" />
      <path d="M21 40 A31 31 0 0 1 70 23" fill="none" stroke="#fff" strokeWidth="3.4" strokeLinecap="round" />
      <path d="M79 61 A31 31 0 0 1 49 82" fill="none" stroke="#fff" strokeWidth="3.4" strokeLinecap="round" />
      <path d="M35 72 V45 Q35 33 47 33 H66 L63 41 H48 Q44 41 44 45 V68 Z" fill="#fff" />
      <path d="M47 47 H66 L63 54 H58 V76 L50 72 V54 H47 Z" fill="#fff" />
    </svg>
  );
}

/**
 * Mark + wordmark ("Freya" orange, "Trading" in the text colour). tone "ink" forces dark text for the always-white invoice paper.
 */
export function Logo({ size = "md", showWordmark = true, tone = "auto", className }: { size?: keyof typeof MARK; showWordmark?: boolean; tone?: "auto" | "ink"; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)} role="img" aria-label="Freya Trading">
      <LogoMark size={MARK[size]} />
      {showWordmark && (
        <span aria-hidden="true" style={{ fontSize: WORD[size], fontWeight: 800, letterSpacing: "-0.01em", lineHeight: 1, color: tone === "ink" ? "#15181D" : "var(--ink)" }}>
          <span style={{ color: "#F86B1B" }}>Freya</span> Trading
        </span>
      )}
    </span>
  );
}
