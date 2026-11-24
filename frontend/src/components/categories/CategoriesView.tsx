"use client";

import { useEffect, useRef, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { ArrowRight, MagnifyingGlass } from "@phosphor-icons/react";
import { CategoryIcon } from "@/components/ui/CategoryIcon";
import type { Category } from "@/types";
import "./categories.css";

/** /categories: one duotone-icon card per category, a live filter (name and sub-categories) and a one-time staggered entrance. */
export function CategoriesView({ categories }: { categories: Category[] }) {
  const [q, setQ] = useState("");
  const ref = useRef<HTMLUListElement>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => { if (e?.isIntersecting) { setSeen(true); io.disconnect(); } }, { threshold: 0.05 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  const term = q.trim().toLowerCase();
  const list = term ? categories.filter((c) => c.name.toLowerCase().includes(term) || (c.subcategories ?? []).some((s) => s.toLowerCase().includes(term))) : categories;

  return (
    <>
      <label className="cats-filter">
        <MagnifyingGlass size="1.125rem" aria-hidden="true" />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter categories" aria-label="Filter categories" />
      </label>
      {list.length === 0 && <p className="cats-empty" role="status">No category matches that. Try “phone” or “rice”.</p>}
      <ul ref={ref} className="cats-grid" data-seen={seen || undefined}>
        {list.map((c, i) => {
          const subs = c.subcategories ?? [];
          return (
            <li key={c.slug} className="cats-item" style={{ "--i": i } as React.CSSProperties}>
              <Link href={c.href ?? `/c/${c.slug}`} className="cat-card">
                <span className="cat-glow" aria-hidden="true" />
                <span className="cat-sheen" aria-hidden="true" />
                <span className="cat-top">
                  <span className="cat-tile"><span className="cat-tile-glow" aria-hidden="true" /><CategoryIcon slug={c.slug} size="1.875rem" className="cat-icon" /></span>
                  <span className="cat-name"><b>{c.name}</b><small>{c.productCount.toLocaleString("en-US")} products</small></span>
                  <span className="cat-go" aria-hidden="true"><span className="cat-a1"><ArrowRight weight="bold" /></span><span className="cat-a2"><ArrowRight weight="bold" /></span></span>
                </span>
                <span className="cat-chips">
                  {subs.slice(0, 2).map((s) => <span key={s} className="cat-chip">{s}</span>)}
                  {subs.length > 2 && <span className="cat-chip cat-more">+{subs.length - 2} more</span>}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </>
  );
}
