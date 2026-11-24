"use client";

import { useCallback, useEffect, useState } from "react";
import { getProducts } from "@/lib/api";
import { ProductCard } from "@/components/product/ProductCard";
import { Button } from "@/components/ui/button";
import { Reveal } from "@/components/ui/reveal";
import { SegmentedControl } from "@/components/ui/primitives";
import { ProductCardSkeleton } from "@/components/product/ProductCardSkeleton";
import { t } from "@/lib/messages";
import type { Product, Seller } from "@/types";

const filters = [
  { label: "All", slug: undefined },
  { label: "Electronics", slug: "electronics" },
  { label: "Fashion", slug: "fashion" },
  { label: "Home & kitchen", slug: "home-kitchen" },
  { label: "Beauty", slug: "beauty" },
] as const;
type Label = (typeof filters)[number]["label"];

export function BestSellers({ sellers }: { sellers: Seller[] }) {
  const [label, setLabel] = useState<Label>("All");
  const [items, setItems] = useState<Product[]>([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (slug: string | undefined, p: number, append: boolean) => {
    setLoading(true);
    const res = await getProducts({ filters: { category: slug }, sort: "best", page: p, pageSize: 10 });
    setItems((prev) => (append ? [...prev, ...res.items] : res.items));
    setTotal(res.total);
    setPage(p);
    setLoading(false);
  }, []);

  useEffect(() => {
    const slug = filters.find((f) => f.label === label)?.slug;
    void load(slug, 1, false);
  }, [label, load]);

  const sellerBy = (slug: string) => sellers.find((s) => s.slug === slug);

  return (
    <section aria-labelledby="best-sellers" className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="best-sellers" className="text-[1.75rem]">{t.sections.bestSellers}</h2>
        <SegmentedControl label="Filter best sellers" options={filters.map((f) => f.label)} value={label} onChange={setLabel} />
      </div>
      <div className="pc-grid" aria-live="polite">
        {items.map((p, i) => <Reveal key={p.id} index={i % 10} y={10} className="h-full"><ProductCard product={p} seller={sellerBy(p.sellerSlug)} /></Reveal>)}
        {loading && Array.from({ length: items.length ? 5 : 10 }, (_, i) => <ProductCardSkeleton key={`s${i}`} />)}
      </div>
      {!loading && items.length === 0 && <p className="text-muted">No products in this category yet.</p>}
      {items.length < total && (
        <div className="flex justify-center">
          <Button variant="outline" size="lg" disabled={loading} onClick={() => void load(filters.find((f) => f.label === label)?.slug, page + 1, true)}>
            {t.sections.loadMore}
          </Button>
        </div>
      )}
    </section>
  );
}
