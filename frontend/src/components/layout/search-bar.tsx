"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { CaretDown, MagnifyingGlass, X } from "@/components/ui/icons";
import { searchProducts } from "@/lib/api";
import { Money } from "@/components/ui/money";
import { t } from "@/lib/messages";
import type { Category, Product } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

// listId is a fixed id from the caller: useId() differed between server and client here and caused a hydration mismatch.
export function SearchBar({ categories, listId }: { categories: Category[]; listId: string }) {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState<Product[]>([]);

  useEffect(() => {
    let live = true;
    if (!q.trim()) {
      setResults([]);
      return;
    }
    const id = setTimeout(() => {
      searchProducts(q).then((r) => live && setResults(r));
    }, 150);
    return () => {
      live = false;
      clearTimeout(id);
    };
  }, [q]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setOpen(false);
    const params = new URLSearchParams({ q });
    if (cat) params.set("c", cat);
    router.push(`/search?${params.toString()}`);
  };

  return (
    <form onSubmit={submit} role="search" className="search-bar relative flex h-11 w-full overflow-visible rounded-control border border-line bg-surface">
      <label className="relative hidden items-center border-r border-line pl-2.5 pr-1.5 md:flex">
        <span className="sr-only">Category</span>
        <select value={cat} onChange={(e) => setCat(e.target.value)} className="appearance-none bg-transparent pr-4 text-[13px] font-medium outline-none">
          <option value="">{t.header.allCategories}</option>
          {categories.map((c) => (
            <option key={c.slug} value={c.slug}>{c.name}</option>
          ))}
        </select>
        <CaretDown size={14} className="pointer-events-none absolute right-2 text-muted" aria-hidden="true" />
      </label>
      <input
        ref={inputRef}
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        placeholder={t.header.searchPlaceholder}
        aria-label="Search products"
        role="combobox"
        aria-controls={listId}
        aria-expanded={open && results.length > 0}
        autoComplete="off"
        className="w-full min-w-0 flex-1 bg-transparent px-2.5 text-[13px]"
      />
      {q && (
        <LiquidButton type="button" variant="icon" bare aria-label="Clear search" onClick={() => { setQ(""); inputRef.current?.focus(); }} className="my-auto size-8 shrink-0">
          <X size={16} weight="bold" aria-hidden="true" />
        </LiquidButton>
      )}
      <LiquidButton type="submit" variant="primary" size="none" className="m-1 gap-1.5 rounded-lg px-2.5 text-sm">
        <MagnifyingGlass size={18} aria-hidden="true" />
        <span className="hidden sm:inline">{t.header.searchButton}</span>
        <span className="sr-only sm:hidden">{t.header.searchButton}</span>
      </LiquidButton>
      {open && results.length > 0 && (
        <ul id={listId} className="absolute left-0 right-0 top-12 z-40 overflow-hidden rounded-card border border-line bg-surface shadow-float">
          {results.map((p) => (
            <li key={p.id}>
              <a href={`/p/${p.slug}`} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm hover:bg-page">
                <span className="line-clamp-1">{p.title}</span>
                <Money amount={p.price} className="shrink-0 font-semibold" />
              </a>
            </li>
          ))}
        </ul>
      )}
    </form>
  );
}
