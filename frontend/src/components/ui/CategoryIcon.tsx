import "./category-icon.css";
import { fallbackIcon } from "@/components/ui/fallback-icon";

/** One shape of an icon. fill = soft tinted shape, stroke = crisp outline, dot = solid. */
type Shape =
  | { k: "fill" | "stroke" | "dot"; rect: [number, number, number, number, number] }
  | { k: "fill" | "stroke" | "dot"; d: string }
  | { k: "fill" | "stroke" | "dot"; c: [number, number, number] }
  | { k: "fill" | "stroke" | "dot"; e: [number, number, number, number] };

const p = (k: "fill" | "stroke" | "dot", d: string): Shape => ({ k, d });
const r = (k: "fill" | "stroke" | "dot", x: number, y: number, w: number, h: number, rx: number): Shape => ({ k, rect: [x, y, w, h, rx] });
const c = (k: "fill" | "stroke" | "dot", cx: number, cy: number, rad: number): Shape => ({ k, c: [cx, cy, rad] });
const both = (d: string): Shape[] => [p("fill", d), p("stroke", d)];

const SHIRT = "M8 3.5 4 6 2.5 10.5 6 11.5V20.5H18V11.5l3.5-1L20 6l-4-2.5c-.7 1.6-2.2 2.6-4 2.6s-3.3-1-4-2.6Z";
const BAG = "M4 8.5h16l-1.3 11.7a1 1 0 0 1-.9.9H6.3a1 1 0 0 1-1-.9Z";
const SOFA = "M2.5 13a2 2 0 0 1 4 0v1.5h11V13a2 2 0 0 1 4 0v4.5a1 1 0 0 1-1 1h-17a1 1 0 0 1-1-1Z";
const BASKET = "M3 10h18l-2 9.2a1 1 0 0 1-1 .8H6a1 1 0 0 1-1-.8Z";

const SHAPES: Record<string, Shape[]> = {
  electronics: [r("fill", 4, 5, 16, 11, 1.8), r("stroke", 4, 5, 16, 11, 1.8), p("stroke", "M2 19.5h20M10 19.5l.5-1.5h3l.5 1.5"), p("stroke", "M7.5 12.5l2.5-2.5 2 1.8 3.5-3.5")],
  mobiles: [r("fill", 6.5, 2.5, 11, 19, 2.8), r("stroke", 6.5, 2.5, 11, 19, 2.8), p("stroke", "M10.5 5.3h3M11 18.6h2")],
  fashion: [...both(SHIRT), p("stroke", "M6 11.5V9M18 11.5V9")],
  "bags-shoes": [...both(BAG), p("stroke", "M8.5 11V7a3.5 3.5 0 0 1 7 0v4")],
  "home-kitchen": [
    p("fill", "M5 10.5h14V17a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3Z"),
    p("stroke", "M5 10.5h14V17a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3ZM3 10.5h18M2.5 13.5H5M19 13.5h2.5M10 8h4"),
    p("stroke", "M9.5 5.5c-.6-.6-.6-1.4 0-2M12 5.5c-.6-.6-.6-1.4 0-2M14.5 5.5c-.6-.6-.6-1.4 0-2"),
  ],
  furniture: [p("fill", SOFA), p("stroke", `${SOFA}M5 11V8a2.5 2.5 0 0 1 2.5-2.5h9A2.5 2.5 0 0 1 19 8v3M5 18.5V20M19 18.5V20`)],
  beauty: [r("fill", 6, 10, 12, 11, 3), p("stroke", "M9 3.5h6v3H9ZM10 6.5v3.5M14 6.5v3.5"), r("stroke", 6, 10, 12, 11, 3), p("stroke", "M9.5 14.5h5"), p("dot", "M19.5 3.2l.5 1.3 1.3.5-1.3.5-.5 1.3-.5-1.3-1.3-.5 1.3-.5Z")],
  medicine: [], // drawn separately (rotated group)
  groceries: [...both(BASKET), p("stroke", "M7.5 10l3-6M16.5 10l-3-6M9 13.5v3M12 13.5v3M15 13.5v3")],
  watches: [c("fill", 12, 12, 5.6), c("stroke", 12, 12, 5.6), p("stroke", "M8.8 7.4 9.5 3h5l.7 4.4M8.8 16.6l.7 4.4h5l.7-4.4M12 9.6V12l1.7 1.2M18.6 11v2")],
  sports: [c("fill", 12, 12, 9), c("stroke", 12, 12, 9), p("stroke", "M12 7.6l3.3 2.4-1.2 3.9H9.9L8.7 10Z"), p("stroke", "M12 7.6V3.2M15.3 10l4.2-1.5M14.1 13.9l2.5 3.6M9.9 13.9l-2.5 3.6M8.7 10 4.5 8.5")],
  books: [p("fill", "M4 4.5h4.8v15H4Z"), p("stroke", "M4 4.5h4.8v15H4ZM8.8 4.5h4.5v15H8.8Z"), p("fill", "M14.2 5.6 18.4 4.6l3.4 14.6-4.2 1Z"), p("stroke", "M14.2 5.6 18.4 4.6l3.4 14.6-4.2 1ZM4 8h4.8M8.8 16h4.5")],
  "baby-kids": [
    c("fill", 12, 13, 7), c("stroke", 6.3, 7.2, 2.4), c("stroke", 17.7, 7.2, 2.4), c("stroke", 12, 13, 7),
    { k: "stroke", e: [12, 15.4, 2.6, 2] }, c("dot", 9.4, 11.6, 0.95), c("dot", 14.6, 11.6, 0.95), c("dot", 12, 14.8, 0.7),
  ],
};

function Draw({ s, strokeOnly }: { s: Shape; strokeOnly: boolean }) {
  if (s.k === "fill" && strokeOnly) return null;
  const cls = s.k === "fill" ? "ci-fill" : s.k === "dot" ? "ci-dot" : "ci-stroke";
  if ("rect" in s) return <rect className={cls} x={s.rect[0]} y={s.rect[1]} width={s.rect[2]} height={s.rect[3]} rx={s.rect[4]} />;
  if ("c" in s) return <circle className={cls} cx={s.c[0]} cy={s.c[1]} r={s.c[2]} />;
  if ("e" in s) return <ellipse className={cls} cx={s.e[0]} cy={s.e[1]} rx={s.e[2]} ry={s.e[3]} />;
  return <path className={cls} d={s.d} />;
}

/**
 * The Freya category icon language: a soft tinted fill, a crisp 1.6px outline and an optional solid dot, in a 24x24 box.
 * Colour comes from `color` (currentColor). `stroke` mode (small sizes in the bar) skips the fill.
 */
export function CategoryIcon({ slug, size = 24, mode = "duo", className }: { slug: string; size?: number | string; mode?: "duo" | "stroke"; className?: string }) {
  const strokeOnly = mode === "stroke";
  const known = slug in SHAPES;
  if (!known) {
    const F = fallbackIcon(slug);
    return <F size={size} weight={strokeOnly ? "regular" : "duotone"} className={className} aria-hidden="true" />;
  }
  return (
    <svg className={`ci ${className ?? ""}`} viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" focusable="false">
      {slug === "medicine" ? (
        <>
          <g transform="rotate(-45 12 12)">
            {!strokeOnly && <path className="ci-fill" d="M12 8.5H7a3.5 3.5 0 0 0 0 7h5Z" />}
            <rect className="ci-stroke" x="3.5" y="8.5" width="17" height="7" rx="3.5" />
            <path className="ci-stroke" d="M12 8.5v7" />
          </g>
          <path className="ci-stroke" d="M17.5 17.5l2 2M20.5 15.5l-1 1" />
        </>
      ) : (
        SHAPES[slug]!.map((s, i) => <Draw key={i} s={s} strokeOnly={strokeOnly} />)
      )}
    </svg>
  );
}
