"use client";

import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import { ArrowRight, ClockCounterClockwise, MagnifyingGlass, Storefront, TrendUp, X } from "@phosphor-icons/react";
import { SquaresFour } from "@/components/ui/icons";
import { DropdownSelect, type SelectOption } from "@/components/ui/dropdown";
import { CategoryIcon } from "@/components/ui/CategoryIcon";
import { ProductImage } from "@/components/ui/product-image";
import { Money } from "@/components/ui/money";
import { getProducts, getSellers, searchProducts } from "@/lib/api";
import { t } from "@/lib/messages";
import type { Category, Product, Seller } from "@/types";
import "./search-bar.css";

const PHRASES = ["wireless earbuds", "rice cooker", "Eid panjabi", "smart watch", "paracetamol"];
const TRENDING = ["wireless earbuds", "smart watch", "Eid panjabi", "rice cooker", "power bank"];
const RECENT_KEY = "ft-recent-searches";

type Row =
  | { type: "category"; key: string; href: string; label: string; slug: string; meta: string }
  | { type: "product"; key: string; href: string; label: string; product: Product }
  | { type: "store"; key: string; href: string; label: string }
  | { type: "recent"; key: string; href: string; label: string };

/** Orange bold for the part of `text` that matches `q`. */
function Hl({ text, q }: { text: string; q: string }) {
  const s = q.trim();
  const i = s ? text.toLowerCase().indexOf(s.toLowerCase()) : -1;
  if (i < 0) return <>{text}</>;
  return <>{text.slice(0, i)}<b className="sb-m">{text.slice(i, i + s.length)}</b>{text.slice(i + s.length)}</>;
}

let popularCache: Product[] | null = null;
let sellersCache: Seller[] | null = null;
const readRecents = (): string[] => { try { return JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]") as string[]; } catch { return []; } };

// listId is a fixed id from the caller: useId() differed between server and client here and caused a hydration mismatch.
export function SearchBar({ categories, listId }: { categories: Category[]; listId: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const reactId = useId();
  const wrap = useRef<HTMLDivElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const hl = useRef<HTMLSpanElement>(null);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [products, setProducts] = useState<Product[]>([]);
  const [stores, setStores] = useState<Seller[]>([]);
  const [popular, setPopular] = useState<Product[]>(popularCache ?? []);
  const [recents, setRecents] = useState<string[]>([]);
  const [idx, setIdx] = useState(-1);
  const [typed, setTyped] = useState("");

  const scopeOptions: SelectOption[] = [
    { value: "all", label: t.header.allCategories, icon: <SquaresFour size="1rem" />, meta: categories.reduce((n, c) => n + c.productCount, 0).toLocaleString("en-US") },
    ...categories.map((c) => ({ value: c.slug, label: c.name, icon: <CategoryIcon slug={c.slug} size="1rem" mode="stroke" />, meta: String(c.productCount) })),
  ];

  const term = q.trim();
  const close = useCallback(() => { setOpen(false); setIdx(-1); inputRef.current?.blur(); }, []);

  // typing placeholder: runs only while the box is idle (not focused, no text)
  useEffect(() => {
    if (open || q) return;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) { setTyped(PHRASES[0]!); return; }
    let i = 0, j = 0, del = false, timer = 0;
    const tick = () => {
      const ph = PHRASES[i]!;
      if (!del) {
        j++; setTyped(ph.slice(0, j));
        if (j === ph.length) { del = true; timer = window.setTimeout(tick, 1400); return; }
        timer = window.setTimeout(tick, 70);
      } else {
        j--; setTyped(ph.slice(0, j));
        if (j === 0) { del = false; i = (i + 1) % PHRASES.length; timer = window.setTimeout(tick, 350); return; }
        timer = window.setTimeout(tick, 35);
      }
    };
    timer = window.setTimeout(tick, 500);
    return () => window.clearTimeout(timer);
  }, [open, q]);

  // "/" focuses the visible search box
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
      const el = e.target as HTMLElement | null;
      if (el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName))) return;
      const inp = inputRef.current;
      if (!inp || inp.offsetParent === null) return;
      e.preventDefault();
      inp.focus();
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);

  // open: load recents and the popular products once
  useEffect(() => {
    if (!open) return;
    setRecents(readRecents());
    if (!popularCache) void getProducts({ sort: "best", pageSize: 12 }).then((r) => { popularCache = r.items.filter((x) => x.images?.[0]).slice(0, 3); setPopular(popularCache); });
    if (!sellersCache) void getSellers().then((s) => { sellersCache = s; });
  }, [open]);

  // results (debounced 150 ms)
  useEffect(() => {
    let live = true;
    if (!term) { setProducts([]); setStores([]); setLoading(false); return; }
    setLoading(true);
    const id = setTimeout(async () => {
      const [p, s] = await Promise.all([searchProducts(term), sellersCache ? Promise.resolve(sellersCache) : getSellers().then((x) => (sellersCache = x))]);
      if (!live) return;
      setProducts(cat ? p.filter((x) => x.categorySlug === cat) : p);
      setStores(s.filter((x) => x.name.toLowerCase().includes(term.toLowerCase())).slice(0, 2));
      setLoading(false);
    }, 150);
    return () => { live = false; clearTimeout(id); };
  }, [term, cat]);

  useEffect(() => { close(); }, [pathname, close]);

  const matchedCats = useMemo(() => (term ? categories.filter((c) => c.name.toLowerCase().includes(term.toLowerCase())).slice(0, 2) : []), [categories, term]);
  const rows: Row[] = useMemo(() => {
    if (!term) return recents.slice(0, 5).map((r) => ({ type: "recent" as const, key: `r-${r}`, href: `/search?q=${encodeURIComponent(r)}`, label: r }));
    return [
      ...matchedCats.map((c) => ({ type: "category" as const, key: `c-${c.slug}`, href: c.href ?? `/c/${c.slug}`, label: c.name, slug: c.slug, meta: `${c.productCount} products` })),
      ...products.slice(0, 5).map((p) => ({ type: "product" as const, key: `p-${p.id}`, href: `/p/${p.slug}`, label: p.title, product: p })),
      ...stores.map((s) => ({ type: "store" as const, key: `s-${s.slug}`, href: `/s/${s.slug}`, label: s.name })),
    ];
  }, [term, recents, matchedCats, products, stores]);
  const optId = (i: number) => `${listId}-opt-${i}`;

  // the ONE highlight element, moved to the active row
  useLayoutEffect(() => {
    const h = hl.current, l = list.current;
    if (!h || !l) return;
    const row = idx >= 0 ? l.querySelector<HTMLElement>(`[data-i="${idx}"]`) : null;
    if (!row) { h.style.opacity = "0"; return; }
    h.style.transform = `translateY(${row.offsetTop}px)`;
    h.style.opacity = "1";
  }, [idx, rows, open]);
  useEffect(() => setIdx(-1), [term]);

  const remember = (s: string) => {
    const v = s.trim();
    if (!v) return;
    const next = [v, ...readRecents().filter((x) => x.toLowerCase() !== v.toLowerCase())].slice(0, 8);
    try { localStorage.setItem(RECENT_KEY, JSON.stringify(next)); } catch {}
    setRecents(next);
  };
  const forget = (s: string | null) => {
    const next = s ? readRecents().filter((x) => x !== s) : [];
    try { localStorage.setItem(RECENT_KEY, JSON.stringify(next)); } catch {}
    setRecents(next);
  };
  const run = (query: string) => {
    remember(query);
    close();
    const params = new URLSearchParams({ q: query });
    if (cat) params.set("c", cat);
    router.push(`/search?${params.toString()}`);
  };
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const row = idx >= 0 ? rows[idx] : null;
    if (row) {
      if (row.type === "recent") return run(row.label);
      if (row.type === "product") remember(term);
      close();
      return router.push(row.href);
    }
    if (term) run(term);
  };
  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!rows.length) return;
      e.preventDefault();
      setOpen(true);
      setIdx((i) => (e.key === "ArrowDown" ? (i + 1) % rows.length : (i <= 0 ? rows.length - 1 : i - 1)));
    } else if (e.key === "Escape") {
      e.preventDefault();
      close();
    }
  };
  const mouse = (e: React.PointerEvent<HTMLFormElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
  };

  const showHint = !open && !q;
  const empty = term && !loading && rows.length === 0;
  const panelId = `${reactId}-panel`;

  return (
    <div ref={wrap} className="sb-wrap" onBlur={(e) => { if (!wrap.current?.contains(e.relatedTarget as Node | null)) { setOpen(false); setIdx(-1); } }}>
      {open && <div className="sb-scrim" aria-hidden="true" onMouseDown={(e) => { e.preventDefault(); close(); }} />}
      <form ref={form} onSubmit={submit} onPointerMove={mouse} role="search" className="search-bar sb" data-focus={open || undefined}>
        <div className="hidden h-full md:block">
          <DropdownSelect aria-label="Search in" variant="plain" className="dd-scope" panelWidth={270} label="Search in" value={cat || "all"} onValueChange={(v) => setCat(v === "all" ? "" : v)} options={scopeOptions} />
        </div>
        <div className="sb-field">
          <input
            ref={inputRef}
            value={q}
            onChange={(e) => { setQ(e.target.value); setOpen(true); }}
            onFocus={() => setOpen(true)}
            onKeyDown={onKeyDown}
            placeholder={open ? "Type a product, brand or store…" : ""}
            aria-label="Search products"
            role="combobox"
            aria-controls={listId}
            aria-expanded={open}
            aria-autocomplete="list"
            aria-activedescendant={idx >= 0 ? optId(idx) : undefined}
            autoComplete="off"
            className="sb-input"
          />
          {showHint && (
            <span className="sb-ph" aria-hidden="true">
              <b>Search</b> <span>{typed}</span><i className="sb-caret" />
            </span>
          )}
        </div>
        {q ? (
          <button type="button" aria-label="Clear search" className="sb-clear" onClick={() => { setQ(""); inputRef.current?.focus(); }}><X size="1rem" weight="bold" aria-hidden="true" /></button>
        ) : (
          <kbd className="sb-kbd" aria-hidden="true">/</kbd>
        )}
        <button type="submit" className="sb-btn" aria-label={t.header.searchButton}>
          {loading ? <span className="sb-spin" aria-hidden="true" /> : (
            <span className="sb-ico" aria-hidden="true">
              <MagnifyingGlass size="1.125rem" weight="bold" className="sb-i1" />
              <ArrowRight size="1.125rem" weight="bold" className="sb-i2" />
            </span>
          )}
          <span className="sb-label">{t.header.searchButton}</span>
          <span className="sb-shine" aria-hidden="true" />
        </button>
      </form>

      {open && (
        <div id={panelId} className="sb-panel" onMouseDown={(e) => e.preventDefault()}>
          <div ref={list} id={listId} role="listbox" aria-label="Search suggestions" className="sb-list">
            <span ref={hl} className="sb-hl" aria-hidden="true" />
            {!term && (
              <>
                {rows.length > 0 && (
                  <div role="group" aria-label="Recent searches">
                    <div className="sb-h"><span><ClockCounterClockwise size="0.875rem" aria-hidden="true" />Recent searches</span><button type="button" onClick={() => forget(null)}>Clear</button></div>
                    {rows.map((r, i) => (
                      <div key={r.key} id={optId(i)} role="option" aria-selected={idx === i} data-i={i} className="sb-row" onClick={() => run(r.label)}>
                        <ClockCounterClockwise size="1rem" aria-hidden="true" className="sb-dim" />
                        <span className="sb-t">{r.label}</span>
                        <button type="button" aria-label={`Remove ${r.label}`} className="sb-x" onClick={(e) => { e.stopPropagation(); forget(r.label); }}><X size="0.875rem" weight="bold" aria-hidden="true" /></button>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
            {term && rows.length > 0 && (
              <div role="group" aria-label="Results">
                {rows.map((r, i) => (
                  <Link key={r.key} id={optId(i)} role="option" aria-selected={idx === i} data-i={i} href={r.href} className="sb-row" onClick={() => remember(term)}>
                    {r.type === "category" && <><span className="sb-tile"><CategoryIcon slug={r.slug} size="1.125rem" /></span><span className="sb-t"><Hl text={r.label} q={term} /></span><span className="sb-dim sb-meta">in categories</span></>}
                    {r.type === "product" && <><ProductImage product={r.product} className="sb-thumb" sizes="32px" /><span className="sb-t"><Hl text={r.label} q={term} /></span><Money amount={r.product.price} className="sb-price" /></>}
                    {r.type === "store" && <><span className="sb-tile"><Storefront size="1.125rem" aria-hidden="true" /></span><span className="sb-t"><Hl text={r.label} q={term} /></span><span className="sb-dim sb-meta">Store</span></>}
                  </Link>
                ))}
              </div>
            )}
            {empty && (
              <div className="sb-empty">
                <p>No results for “{term}”</p>
                <div className="sb-chips">{TRENDING.slice(0, 3).map((s) => <button key={s} type="button" className="sb-chip" onClick={() => { setQ(s); inputRef.current?.focus(); }}>{s}</button>)}</div>
              </div>
            )}
          </div>

          {!term && (
            <>
              <div className="sb-sec">
                <div className="sb-h"><span><TrendUp size="0.875rem" aria-hidden="true" />Trending in Bangladesh</span></div>
                <div className="sb-chips">
                  {TRENDING.map((s, i) => <button key={s} type="button" className="sb-chip" onClick={() => run(s)}><em>#{i + 1}</em>{s}</button>)}
                </div>
              </div>
              {popular.length > 0 && (
                <div className="sb-sec">
                  <div className="sb-h"><span>Popular right now</span></div>
                  <div className="sb-pop">
                    {popular.map((p) => (
                      <Link key={p.id} href={`/p/${p.slug}`} className="sb-card" onClick={close}>
                        <ProductImage product={p} className="sb-card-img" sizes="120px" priority />
                        <span className="sb-card-t">{p.title}</span>
                        <Money amount={p.price} className="sb-card-p" />
                      </Link>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
          <div className="sb-foot" aria-hidden="true"><span><kbd>↑</kbd><kbd>↓</kbd> to move</span><span><kbd>Enter</kbd> to search</span><span><kbd>Esc</kbd> to close</span></div>
        </div>
      )}
    </div>
  );
}
