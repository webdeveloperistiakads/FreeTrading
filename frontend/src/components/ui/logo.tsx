import { cn } from "@/lib/utils";

export function Logo({ variant = "light", className }: { variant?: "light" | "dark"; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)} aria-label="Freya Trading">
      <svg width="32" height="32" viewBox="0 0 32 32" role="img" aria-hidden="true">
        <circle cx="16" cy="16" r="16" fill="var(--brand)" />
        <text
          x="16"
          y="20.5"
          textAnchor="middle"
          fontFamily="var(--font-inter-tight), sans-serif"
          fontWeight="800"
          fontSize="13"
          letterSpacing="-0.5"
          fill="#fff"
        >
          FT
        </text>
      </svg>
      <span className="font-display text-[20px] font-extrabold tracking-tight">
        <span className="text-brand">Freya</span>{" "}
        <span className={variant === "dark" ? "text-white" : "text-ink"}>Trading</span>
      </span>
    </span>
  );
}
