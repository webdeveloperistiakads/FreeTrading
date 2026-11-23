"use client";

import { Link } from "@/lib/view-transitions";
import { motion, useReducedMotion } from "framer-motion";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Lightning, List, Pill } from "@/components/ui/icons";
import { MegaMenu, type MegaCategory } from "@/components/ui/dropdown";
import { fallbackIcon } from "@/components/ui/fallback-icon";
import { megaColumns } from "@/config/mega-menu";
import { useEscape } from "@/components/ui/overlays";
import { t } from "@/lib/messages";
import { cn } from "@/lib/utils";
import type { Category } from "@/types";

const ALL = "all";
const item =
  "relative z-0 inline-flex h-9 shrink-0 items-center gap-2 whitespace-nowrap rounded-full px-4 text-[13px] font-semibold transition-colors duration-150";

/** Which nav item the current URL belongs to: "all" on the home page, the slug on /c/[slug], otherwise none. */
function keyFromPath(pathname: string): string | null {
  if (pathname === "/") return ALL;
  const m = /^\/c\/([^/]+)/.exec(pathname);
  return m?.[1] ?? null;
}

export function CategoryNav({ categories }: { categories: Category[] }) {
  const reduce = useReducedMotion();
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const [active, setActive] = useState<string | null>(() => keyFromPath(pathname));
  const [hover, setHover] = useState<string | null>(null);
  const rowRef = useRef<HTMLDivElement>(null);
  useEscape(() => setMenuOpen(false), menuOpen);
  const nav = categories.filter((c) => c.showInNav);
  const mega: MegaCategory[] = categories.map((c) => {
    const I = fallbackIcon(c.slug);
    return {
      id: c.slug,
      label: c.name,
      href: c.href ?? `/c/${c.slug}`,
      icon: <I size={16} />,
      count: c.productCount,
      columns: (megaColumns[c.slug] ?? []).map(([heading, links]) => ({ heading, links: links.map((l) => ({ label: l, href: c.slug === "medicine" ? `/medicine?q=${encodeURIComponent(l)}` : `/search?q=${encodeURIComponent(l)}&c=${c.slug}` })) })),
      promo: { kicker: "FLASH SALE", title: `${c.name} up to 40% off`, href: "/flash-sale", cta: "Shop now" },
    };
  });

  // The URL is the source of truth, so the active item survives reloads and back/forward.
  useEffect(() => setActive(keyFromPath(pathname)), [pathname]);

  // On small screens the row scrolls sideways: keep the active item in view.
  useEffect(() => {
    if (!active) return;
    rowRef.current?.querySelector<HTMLElement>(`[data-key="${active}"]`)?.scrollIntoView({ inline: "center", block: "nearest", behavior: reduce ? "auto" : "smooth" });
  }, [active, reduce]);

  const target = hover ?? active;
  const spring = reduce ? { duration: 0 } : { type: "spring" as const, stiffness: 500, damping: 22, mass: 0.8 };

  /** The single jelly pill. It is shared between items (layoutId), so it slides, stretches a little and wobbles to rest. */
  const pill = (key: string) =>
    target === key ? (
      <motion.span
        layoutId="nav-pill"
        aria-hidden="true"
        className="absolute inset-0 -z-10 rounded-full bg-strong"
        initial={reduce ? false : { scaleX: 1.08, scaleY: 0.92 }}
        animate={{ scaleX: 1, scaleY: 1 }}
        transition={spring}
      />
    ) : null;

  const text = (key: string) => (target === key ? "text-white" : "text-ink");
  const space = (e: React.KeyboardEvent<HTMLElement>) => {
    if (e.key === " ") {
      e.preventDefault();
      e.currentTarget.click();
    }
  };

  return (
    <div className="relative border-b border-line bg-surface">
      <div className="container-page flex h-12 items-center gap-2">
        <div
          ref={rowRef}
          className="no-scrollbar relative flex flex-1 items-center gap-1 overflow-x-auto"
          onMouseLeave={() => setHover(null)}
          onBlur={(e) => {
            if (!rowRef.current?.contains(e.relatedTarget as Node | null)) setHover(null);
          }}
        >
          <MegaMenu
            categories={mega}
            open={menuOpen}
            onOpenChange={(o) => {
              setMenuOpen(o);
              if (o) setActive(ALL);
            }}
            triggerProps={{
              "data-key": ALL,
              "aria-current": active === ALL ? "page" : undefined,
              style: { outlineOffset: -2 },
              onMouseEnter: () => setHover(ALL),
              onFocus: () => setHover(ALL),
            }}
            className={cn(item, "text-ink transition-none", target === ALL && "text-white")}
          >
            {pill(ALL)}
            <List size={18} aria-hidden="true" />
            {t.nav.all}
          </MegaMenu>
          <nav aria-label="Categories" className="flex items-center gap-1">
            {nav.map((c) => (
              <Link
                key={c.slug}
                href={c.href ?? `/c/${c.slug}`}
                data-key={c.slug}
                aria-current={active === c.slug ? "page" : undefined}
                onClick={() => setActive(c.slug)}
                onMouseEnter={() => setHover(c.slug)}
                onFocus={() => setHover(c.slug)}
                onKeyDown={space}
                className={cn(item, text(c.slug))}
              >
                {pill(c.slug)}
                {c.slug === "medicine" && <Pill size={16} className="text-brand" aria-hidden="true" />}
                {c.name}
              </Link>
            ))}
          </nav>
        </div>
        <Link href="/flash-sale" className="flex shrink-0 items-center gap-1 text-[13px] font-bold text-brand">
          <Lightning size={18} weight="fill" aria-hidden="true" />
          {t.nav.flash}
        </Link>
      </div>
    </div>
  );
}
