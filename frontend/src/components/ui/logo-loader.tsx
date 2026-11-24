import Image from "next/image";
import { cn } from "@/lib/utils";

const px = { sm: 20, md: 56, lg: 96 } as const;

/**
 * Freya "FT" mark with a thin spinning arc around it.
 * The mark breathes gently (scale 1 to 1.06) and a ~90 degree brand-orange arc spins at 0.9s per turn,
 * over a faint full ring. Only transform is animated, so it costs no layout and never blocks input.
 *  - tone "brand": orange arc (for light backgrounds, pages and splash)
 *  - tone "current": uses the surrounding text colour (for buttons, where an orange arc would vanish)
 * `label` adds "Loading Freya Trading..." under the large size, fading in after 600ms.
 */
export function LogoLoader({
  size = "md",
  tone = "brand",
  label = false,
  className,
}: {
  size?: keyof typeof px;
  tone?: "brand" | "current";
  label?: boolean;
  className?: string;
}) {
  const d = px[size];
  const stroke = tone === "brand" ? "var(--brand)" : "currentColor";
  return (
    <span role="status" aria-live="polite" className={cn("inline-flex flex-col items-center gap-3", className)}>
      <span className="relative inline-block" style={{ width: d, height: d }}>
        <svg viewBox="0 0 100 100" className="absolute inset-0 size-full" aria-hidden="true">
          <circle cx="50" cy="50" r="46" fill="none" stroke={stroke} strokeOpacity="0.15" strokeWidth={size === "sm" ? 8 : 4} />
          <g className="logo-loader-arc">
            <circle cx="50" cy="50" r="46" fill="none" stroke={stroke} strokeWidth={size === "sm" ? 8 : 4} strokeLinecap="round" strokeDasharray="72 217" />
          </g>
        </svg>
        <Image
          src="/brand/favicon.png"
          alt=""
          width={d}
          height={d}
          className="logo-loader-mark absolute inset-[16%] size-[68%]"
          aria-hidden="true"
        />
      </span>
      {size === "lg" && label ? <span className="logo-loader-text inline-block w-[16.25rem] text-center text-sm text-muted">Loading Freya Trading…</span> : <span className="sr-only">Loading</span>}
    </span>
  );
}
