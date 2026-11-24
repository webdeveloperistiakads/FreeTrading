"use client";

import { Link } from "@/lib/view-transitions";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { CaretDown, Lightning, List } from "@/components/ui/icons";
import { MegaMenu, Dropdown, DropdownItem, type MegaCategory } from "@/components/ui/dropdown";
import { CategoryIcon } from "@/components/ui/CategoryIcon";
import { megaColumns } from "@/config/mega-menu";
import { t } from "@/lib/messages";
import { cn } from "@/lib/utils";
import type { Category } from "@/types";
import "./category-nav.css";

const GAP = 6;

/** Which category the URL belongs to: the slug on /c/[slug], "medicine" on /medicine, otherwise none. */
function keyFromPath(pathname: string): string | null {
  if (pathname.startsWith("/medicine")) return "medicine";
  return /^\/c\/([^/]+)/.exec(pathname)?.[1] ?? null;
}

const hrefOf = (c: Category) => c.href ?? `/c/${c.slug}`;

/**
 * Category bar ("priority plus"): All categories pinned left, as many categories as fit, a More menu for the rest (the active
 * category is always kept in the bar), Flash sale pinned right. One pill slides to the active item; a faint ghost follows the mouse.
 * At 760px and below the track scrolls instead, with faded edges, centred on the active item.
 */
export function CategoryNav({ categories }: { categories: Category[] }) {
  const pathname = usePathname();
  const active = keyFromPath(pathname);
  const [menuOpen, setMenuOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [vis, setVis] = useState<string[] | null>(null);
  const [mobile, setMobile] = useState(false);
  const region = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const measure = useRef<HTMLDivElement>(null);
  const pill = useRef<HTMLSpanElement>(null);
  const ghost = useRef<HTMLSpanElement>(null);
  const placed = useRef(false);

  const mega: MegaCategory[] = categories.map((c) => ({
    id: c.slug,
    label: c.name,
    href: hrefOf(c),
    icon: <CategoryIcon slug={c.slug} size="1rem" mode="stroke" />,
    count: c.productCount,
    columns: (megaColumns[c.slug] ?? []).map(([heading, links]) => ({ heading, links: links.map((l) => ({ label: l, href: c.slug === "medicine" ? `/medicine?q=${encodeURIComponent(l)}` : `/search?q=${encodeURIComponent(l)}&c=${c.slug}` })) })),
    promo: { kicker: "FLASH SALE", title: `${c.name} up to 40% off`, href: "/flash-sale", cta: "Shop now" },
  }));

  const fit = useCallback(() => {
    const mq = matchMedia("(max-width: 760px)").matches;
    setMobile(mq);
    const reg = region.current, m = measure.current;
    if (mq || !reg || !m) {
      setVis(categories.map((c) => c.slug));
      return;
    }
    const w = categories.map((c) => m.querySelector<HTMLElement>(`[data-m="${c.slug}"]`)?.offsetWidth ?? 0);
    const moreW = m.querySelector<HTMLElement>('[data-m="more"]')?.offsetWidth ?? 80;
    const avail = reg.clientWidth;
    const n = categories.length;
    const sum = (idx: number[]) => idx.reduce((a, i) => a + (w[i] ?? 0), 0) + GAP * Math.max(0, idx.length - 1);
    const all = categories.map((_, i) => i);
    if (sum(all) <= avail) {
      setVis(categories.map((c) => c.slug));
      return;
    }
    const room = avail - moreW - GAP;
    let k = 0;
    while (k < n && sum(all.slice(0, k + 1)) <= room) k++;
    k = Math.max(1, k);
    const ai = active ? categories.findIndex((c) => c.slug === active) : -1;
    let idx = all.slice(0, k);
    if (ai >= k) {
      // the active category is pushed out: it takes the last visible slot (shrinking the bar if it is wider than the one it replaces)
      let j = k - 1;
      while (j > 0 && sum([...all.slice(0, j), ai]) > room) j--;
      idx = [...all.slice(0, j), ai];
    }
    setVis(idx.map((i) => categories[i]!.slug));
  }, [categories, active]);

  // measure on mount / when the active category changes, after fonts load, and on resize
  useLayoutEffect(() => {
    fit();
  }, [fit]);
  useEffect(() => {
    let raf = 0;
    const run = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(fit); };
    const ro = new ResizeObserver(run);
    if (region.current) ro.observe(region.current);
    void document.fonts?.ready.then(run);
    addEventListener("resize", run);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); removeEventListener("resize", run); };
  }, [fit]);

  useEffect(() => setMoreOpen(false), [pathname]);

  const shown = vis ? vis.map((s) => categories.find((c) => c.slug === s)!).filter(Boolean) : categories;
  const hidden = vis ? categories.filter((c) => !vis.includes(c.slug)) : [];

  // place the sliding pill under the active item (no animation on the very first placement)
  useLayoutEffect(() => {
    const p = pill.current, tr = track.current;
    if (!p || !tr) return;
    const el = active ? tr.querySelector<HTMLElement>(`[data-key="${active}"]`) : null;
    if (!el || !vis) { p.style.opacity = "0"; return; }
    p.style.transition = placed.current ? "" : "none";
    p.style.width = `${el.offsetWidth}px`;
    p.style.transform = `translateX(${el.offsetLeft}px)`;
    p.style.opacity = "1";
    if (!placed.current) { void p.offsetWidth; p.style.transition = ""; placed.current = true; }
  }, [active, vis]);

  // small screens: centre the active item
  useEffect(() => {
    if (!mobile || !vis) return;
    const tr = track.current;
    const el = active ? tr?.querySelector<HTMLElement>(`[data-key="${active}"]`) : null;
    if (!tr || !el) return;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    tr.scrollTo({ left: el.offsetLeft - (tr.clientWidth - el.offsetWidth) / 2, behavior: reduced ? "auto" : "smooth" });
  }, [active, mobile, vis]);

  const moveGhost = (e: React.MouseEvent<HTMLElement>) => {
    const g = ghost.current, el = e.currentTarget;
    if (!g || mobile) return;
    g.style.width = `${el.offsetWidth}px`;
    g.style.transform = `translateX(${el.offsetLeft}px)`;
    g.style.opacity = "1";
  };

  const item = (c: Category, measuring = false) => (
    <Link
      key={c.slug}
      href={hrefOf(c)}
      {...(measuring ? { "data-m": c.slug, tabIndex: -1 } : { "data-key": c.slug, "aria-current": active === c.slug ? ("page" as const) : undefined, onMouseEnter: moveGhost })}
      className="cn-item"
    >
      <CategoryIcon slug={c.slug} size="1rem" mode="stroke" />
      {c.name}
    </Link>
  );

  return (
    <div className="cn-bar" data-ready={vis ? "true" : "false"} data-mobile={mobile || undefined}>
      <div className="container-page cn-row">
        <MegaMenu
          categories={mega}
          open={menuOpen}
          onOpenChange={setMenuOpen}
          triggerProps={{ "aria-label": t.nav.all }}
          className={cn("cn-all", pathname === "/" && "cn-all-home")}
        >
          <List size="1.125rem" aria-hidden="true" />
          <span className="cn-all-label">{t.nav.all}</span>
        </MegaMenu>
        <i className="cn-div" aria-hidden="true" />

        <div ref={region} className="cn-region">
          <nav aria-label="Categories" ref={track} className="cn-track" onMouseLeave={() => { if (ghost.current) ghost.current.style.opacity = "0"; }}>
            <span ref={ghost} className="cn-ghost" aria-hidden="true" />
            <span ref={pill} className="cn-pill" aria-hidden="true" />
            {shown.map((c) => item(c))}
          </nav>
          {!mobile && hidden.length > 0 && (
            <Dropdown
              open={moreOpen}
              onOpenChange={setMoreOpen}
              align="end"
              width={260}
              aria-label="More categories"
              trigger={
                <button type="button" className="cn-item cn-more" data-open={moreOpen || undefined}>
                  More
                  <b className="cn-count">{hidden.length}</b>
                  <CaretDown size="0.875rem" weight="bold" aria-hidden="true" className="cn-caret" />
                </button>
              }
            >
              {hidden.map((c) => (
                <DropdownItem key={c.slug} href={hrefOf(c)} label={c.name} icon={<CategoryIcon slug={c.slug} size="1.125rem" mode="stroke" />} meta={String(c.productCount)} onSelect={() => setMoreOpen(false)} />
              ))}
            </Dropdown>
          )}
          {/* invisible copy of every item, used only to measure widths */}
          <div ref={measure} className="cn-measure" aria-hidden="true">
            {categories.map((c) => item(c, true))}
            <span data-m="more" className="cn-item cn-more">More<b className="cn-count">{categories.length}</b><CaretDown size="0.875rem" weight="bold" /></span>
          </div>
        </div>

        <Link href="/flash-sale" className="cn-flash">
          <Lightning size="1rem" weight="fill" aria-hidden="true" />
          {t.nav.flash}
          <i className="cn-live" aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}
