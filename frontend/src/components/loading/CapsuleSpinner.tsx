import "./capsule-loader.css";

/** The small capsule spinner for the Medicine section: a capsule that flips half a turn, then rests. (The FT spinner stays everywhere else.) */
export function CapsuleSpinner({ size = 20, tone = "brand", className }: { size?: number | string; tone?: "brand" | "onBrand"; className?: string }) {
  return (
    <svg className={`cs ${tone === "onBrand" ? "cs-on" : ""} ${className ?? ""}`} viewBox="0 0 24 24" width={size} height={size} overflow="visible" aria-hidden="true" focusable="false">
      <path className="f" d="M12 7.5H8.5a4.5 4.5 0 0 0 0 9H12z" />
      <rect className="o" x="4" y="7.5" width="16" height="9" rx="4.5" fill="none" stroke="currentColor" strokeWidth="1.7" />
    </svg>
  );
}
