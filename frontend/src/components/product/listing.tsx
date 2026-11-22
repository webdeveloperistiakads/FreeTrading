"use client";

import { useCallback, useEffect, useState } from "react";
import { getProducts, type ProductQuery } from "@/lib/api";
import { ProductCard } from "@/components/product/product-card";
import { Button, ButtonLink } from "@/components/ui/button";
import { Reveal } from "@/components/ui/reveal";
import { motion, useReducedMotion } from "framer-motion";
import { Drawer } from "@/components/ui/overlays";
import { EmptyState, ProductCardSkeleton } from "@/components/ui/primitives";
import { CaretLeft, CaretRight, SlidersHorizontal } from "@/components/ui/icons";
import { FREE_DELIVERY_THRESHOLD } from "@/config/site";
import { formatMoney } from "@/lib/format";
import type { Category, Seller } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

type Sort = NonNullable<ProductQuery["sort"]>;
const sorts: { value: Sort; label: string }[] = [
  { value: "best", label: "Best match" },
  { value: "price-asc", label: "Price low–high" },
  { value: "price-desc", label: "Price high–low" },
  { value: "newest", label: "Newest" },
  { value: "rating", label: "Top rated" },
];

const PAGE_SIZE = 15;
const priceRanges = [
  { label: "Any price", min: undefined, max: undefined },
  // <option> cannot hold elements, so these labels use the plain-text formatter.
  { label: `Under ${formatMoney(1000)}`, min: undefined, max: 999 },
  { label: `${formatMoney(1000)} – ${formatMoney(2000)}`, min: 1000, max: 2000 },
  { label: `${formatMoney(2000)} – ${formatMoney(3000)}`, min: 2000, max: 3000 },
  { label: `Over ${formatMoney(3000)}`, min: 3001, max: undefined },
] as const;

interface Props {
  base: NonNullable<ProductQuery["filters"]>;
  sellers: Seller[];
  categories: Category[];
  lockSeller?: boolean;
}

export function Listing({ base, sellers, categories, lockSeller }: Props) {
  const [sort, setSort] = useState<Sort>("best");
  const [page, setPage] = useState(1);
  const [priceIdx, setPriceIdx] = useState(0);
  const [minRating, setMinRating] = useState<number | undefined>();
  const [returnDays, setReturnDays] = useState<7 | 3 | undefined>();
  const [seller, setSeller] = useState<string | undefined>(base.seller);
  const [freeDelivery, setFreeDelivery] = useState(false);
  const [data, setData] = useState<{ items: Awaited<ReturnType<typeof getProducts>>["items"]; total: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [sheet, setSheet] = useState(false);
  const [fresh, setFresh] = useState(true); // true until the first list has been shown; later changes crossfade instead of staggering
  const reduce = useReducedMotion();
  const gridKey = `${sort}|${page}|${priceIdx}|${minRating}|${returnDays}|${seller}|${freeDelivery}`;

  const range = priceRanges[priceIdx] ?? priceRanges[0];

  const load = useCallback(async () => {
    setLoading(true);
    const res = await getProducts({
      filters: {
        ...base,
        seller: seller ?? base.seller,
        minPrice: freeDelivery && FREE_DELIVERY_THRESHOLD !== null ? Math.max(range.min ?? 0, FREE_DELIVERY_THRESHOLD) : range.min,
        maxPrice: range.max,
        minRating,
        returnDays,
      },
      sort,
      page,
      pageSize: PAGE_SIZE,
    });
    setData({ items: res.items, total: res.total });
    setLoading(false);
    setTimeout(() => setFresh(false), 600);
  }, [base, seller, freeDelivery, range.min, range.max, minRating, returnDays, sort, page]);

  useEffect(() => {
    void load();
  }, [load]);

  const reset = () => {
    setPriceIdx(0);
    setMinRating(undefined);
    setReturnDays(undefined);
    setSeller(base.seller);
    setFreeDelivery(false);
    setPage(1);
  };
  const change = <T,>(setter: (v: T) => void) => (v: T) => {
    setter(v);
    setPage(1);
  };

  const field = "w-full rounded-control border border-line bg-surface px-3 py-2 text-sm";
  const filters = (
    <div className="space-y-6 text-sm">
      <fieldset className="space-y-2">
        <legend className="mb-2 font-semibold">Price</legend>
        <select aria-label="Price range" className={field} value={priceIdx} onChange={(e) => change(setPriceIdx)(Number(e.target.value))}>
          {priceRanges.map((r, i) => <option key={r.label} value={i}>{r.label}</option>)}
        </select>
      </fieldset>
      <fieldset className="space-y-2">
        <legend className="mb-2 font-semibold">Rating</legend>
        {[undefined, 4, 3].map((r) => (
          <label key={String(r)} className="flex items-center gap-2">
            <input type="radio" name="rating" checked={minRating === r} onChange={() => change(setMinRating)(r)} className="accent-brand" />
            {r ? `${r}★ and up` : "Any rating"}
          </label>
        ))}
      </fieldset>
      <fieldset className="space-y-2">
        <legend className="mb-2 font-semibold">Return window</legend>
        {([undefined, 7, 3] as const).map((r) => (
          <label key={String(r)} className="flex items-center gap-2">
            <input type="radio" name="return" checked={returnDays === r} onChange={() => change(setReturnDays)(r)} className="accent-brand" />
            {r ? `${r}-day return` : "Any"}
          </label>
        ))}
      </fieldset>
      {!lockSeller && (
        <fieldset className="space-y-2">
          <legend className="mb-2 font-semibold">Seller</legend>
          <select aria-label="Seller" className={field} value={seller ?? ""} onChange={(e) => change(setSeller)(e.target.value || undefined)}>
            <option value="">All sellers</option>
            {sellers.map((s) => <option key={s.slug} value={s.slug}>{s.name}</option>)}
          </select>
        </fieldset>
      )}
      <label className={`flex items-center gap-2 ${FREE_DELIVERY_THRESHOLD === null ? "opacity-60" : ""}`}>
        <input type="checkbox" checked={freeDelivery} disabled={FREE_DELIVERY_THRESHOLD === null} onChange={(e) => change(setFreeDelivery)(e.target.checked)} className="accent-brand" />
        Free delivery
        {FREE_DELIVERY_THRESHOLD === null && <span className="text-xs text-muted">(set at checkout)</span>}
      </label>
      <Button variant="outline" size="sm" onClick={reset} className="w-full">Clear filters</Button>
    </div>
  );

  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
      <aside className="hidden lg:block" aria-label="Filters">
        <div className="sticky top-4 rounded-card border border-line bg-surface p-5">{filters}</div>
      </aside>

      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted" aria-live="polite">{loading ? "Loading…" : `${data?.total ?? 0} products`}</p>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" className="lg:hidden" onClick={() => setSheet(true)}>
              <SlidersHorizontal size={18} aria-hidden="true" /> Filters
            </Button>
            <label className="flex items-center gap-2 text-sm">
              <span className="sr-only sm:not-sr-only">Sort</span>
              <select aria-label="Sort" className="rounded-control border border-line bg-surface px-3 py-2 text-sm" value={sort} onChange={(e) => change(setSort)(e.target.value as Sort)}>
                {sorts.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
              </select>
            </label>
          </div>
        </div>

        {loading && !data ? (
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">{Array.from({ length: 10 }, (_, i) => <ProductCardSkeleton key={i} />)}</div>
        ) : data && data.items.length > 0 ? (
          <motion.div
            key={gridKey}
            initial={reduce || fresh ? false : { opacity: 0 }}
            animate={{ opacity: loading ? 0.6 : 1 }}
            transition={{ duration: 0.2 }}
            className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5"
          >
            {data.items.map((p, i) => (
              <Reveal key={p.id} index={i} stagger={0.03} max={12} y={14} disabled={!fresh} className="h-full">
                <ProductCard product={p} seller={sellers.find((s) => s.slug === p.sellerSlug)} />
              </Reveal>
            ))}
          </motion.div>
        ) : (
          <EmptyState
            title="No products match"
            body="Try clearing a filter, or browse a category."
            action={
              <div className="flex flex-wrap justify-center gap-2">
                <Button variant="outline" onClick={reset}>Clear filters</Button>
                {categories.slice(0, 4).map((c) => <ButtonLink key={c.slug} href={`/c/${c.slug}`} variant="outline">{c.name}</ButtonLink>)}
              </div>
            }
          />
        )}

        {totalPages > 1 && (
          <nav aria-label="Pagination" className="flex items-center justify-center gap-2 pt-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)} aria-label="Previous page"><CaretLeft size={18} /></Button>
            {Array.from({ length: totalPages }, (_, i) => i + 1).map((n) => (
              <LiquidButton key={n} type="button" variant={n === page ? "dark" : "soft"} size="none" onClick={() => setPage(n)} aria-current={n === page ? "page" : undefined} className="size-9 p-0 text-sm">{n}</LiquidButton>
            ))}
            <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} aria-label="Next page"><CaretRight size={18} /></Button>
          </nav>
        )}
      </div>

      <Drawer open={sheet} onOpenChange={setSheet} title="Filters" side="bottom">
        <div className="p-5">{filters}<Button className="mt-4 w-full" onClick={() => setSheet(false)}>Show results</Button></div>
      </Drawer>
    </div>
  );
}

export function PageHead({ title, crumbs, sub }: { title: string; crumbs: React.ReactNode; sub?: React.ReactNode }) {
  return (
    <div className="mb-6 space-y-2">
      {crumbs}
      <h1 className="title-in text-[34px] md:text-[40px]">{title}</h1>
      {sub && <p className="text-muted">{sub}</p>}
    </div>
  );
}

