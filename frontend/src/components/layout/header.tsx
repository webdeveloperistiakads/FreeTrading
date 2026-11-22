"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Heart, Search, ShoppingCart } from "lucide-react";
import { Logo } from "@/components/ui/logo";
import { SearchBar } from "@/components/layout/search-bar";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { MiniCart } from "@/components/layout/mini-cart";
import { useCart, useWishlist } from "@/lib/stores";
import { t } from "@/lib/messages";
import type { Category } from "@/types";

export function Header({ categories }: { categories: Category[] }) {
  const cartCount = useCart((s) => s.items.reduce((n, i) => n + i.qty, 0));
  const setOpen = useCart((s) => s.setOpen);
  const wishCount = useWishlist((s) => s.ids.length);
  const [mounted, setMounted] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  useEffect(() => setMounted(true), []);

  return (
    <header className="border-b border-line bg-surface">
      <div className="container-page flex h-[72px] items-center gap-3 md:gap-6">
        {searchOpen ? (
          <div className="flex flex-1 items-center gap-2 md:hidden">
            <SearchBar categories={categories} />
            <button type="button" onClick={() => setSearchOpen(false)} className="text-sm font-semibold">Close</button>
          </div>
        ) : (
          <Link href="/" className="shrink-0" aria-label="Freya Trading home">
            <Logo />
          </Link>
        )}
        <div className="hidden flex-1 md:block">
          <SearchBar categories={categories} />
        </div>
        <div className={searchOpen ? "hidden" : "ml-auto flex items-center gap-2 md:ml-0 md:gap-4"}>
          <button type="button" aria-label="Search" onClick={() => setSearchOpen(true)} className="rounded-lg p-2 hover:bg-black/5 md:hidden">
            <Search size={20} />
          </button>
          <ThemeToggle />
          <Link href="/coming-soon" className="hidden text-sm font-semibold hover:text-brand sm:block">{t.header.signIn}</Link>
          <Link href="/wishlist" aria-label={`${t.header.wishlist}${mounted ? `, ${wishCount} items` : ""}`} className="relative rounded-lg p-2 hover:bg-black/5">
            <Heart size={20} />
            {mounted && wishCount > 0 && <span className="absolute right-0 top-0 flex size-4 items-center justify-center rounded-full bg-brand text-[10px] font-bold text-white">{wishCount}</span>}
          </Link>
          <button type="button" onClick={() => setOpen(true)} className="flex h-10 items-center gap-2 rounded-control bg-ink px-3 text-sm font-semibold text-white hover:bg-slate-deep md:px-4" aria-label={`${t.header.cart}${mounted ? `, ${cartCount} items` : ""}`}>
            <ShoppingCart size={17} aria-hidden="true" />
            <span className="hidden sm:inline">{t.header.cart}</span>
            {mounted && cartCount > 0 && <span className="flex size-5 items-center justify-center rounded-full bg-brand text-[11px] font-bold">{cartCount}</span>}
          </button>
        </div>
      </div>
      <MiniCart />
    </header>
  );
}
