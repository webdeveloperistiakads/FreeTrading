"use client";

import { useEffect, useRef, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { ViewAllButton } from "@/components/ui/ViewAllButton";
import { CategoryIcon } from "@/components/ui/CategoryIcon";
import { t } from "@/lib/messages";
import type { Category } from "@/types";
import "./shop-category.css";

/** Home "Shop by category": one rich duotone icon tile per category (no photos). Items fade up one after another when the section enters the viewport. */
export function ShopByCategory({ categories }: { categories: Category[] }) {
  const ref = useRef<HTMLElement>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => { if (e?.isIntersecting) { setSeen(true); io.disconnect(); } }, { threshold: 0.12 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return (
    <section ref={ref} aria-labelledby="shop-by-category" className="sbc" data-seen={seen || undefined}>
      <div className="sbc-head">
        <div>
          <div className="sbc-kicker">Browse</div>
          <h2 id="shop-by-category" className="sbc-title">{t.sections.shopByCategory}</h2>
        </div>
        <ViewAllButton href="/categories" label="All categories" />
      </div>
      <ul className="sbc-grid">
        {categories.map((c, i) => (
          <li key={c.slug} className="sbc-item" style={{ "--i": i } as React.CSSProperties}>
            <Link href={c.href ?? `/c/${c.slug}`} className="sbc-link">
              <span className="sbc-tile">
                <span className="sbc-glow" aria-hidden="true" />
                <span className="sbc-sheen" aria-hidden="true" />
                <CategoryIcon slug={c.slug} size="2.75rem" className="sbc-icon" />
              </span>
              <span className="sbc-name">{c.name}</span>
              <span className="sbc-sub"><span><i>{c.productCount.toLocaleString("en-US")} products</i><i>Shop now →</i></span></span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
