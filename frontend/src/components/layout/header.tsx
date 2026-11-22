"use client";

import { Link } from "next-view-transitions";
import { usePathname } from "next/navigation";
import { MOCK_USER } from "@/lib/api";
import { useEffect, useState } from "react";
import { Heart, MagnifyingGlass, ShoppingCartSimple, UserCircle } from "@/components/ui/icons";
import { Logo } from "@/components/ui/logo";
import { SearchBar } from "@/components/layout/search-bar";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import dynamic from "next/dynamic";
import { useCart, useWishlist } from "@/lib/stores";
import { t } from "@/lib/messages";
import type { Category } from "@/types";

// The cart drawer (and its dialog code) loads the first time the cart is opened, not with every page.
const MiniCart = dynamic(() => import("@/components/layout/mini-cart").then((m) => m.MiniCart), { ssr: false });

export function Header({ categories }: { categories: Category[] }) {
  const cartCount = useCart((s) => s.items.reduce((n, i) => n + i.qty, 0));
  const setOpen = useCart((s) => s.setOpen);
  const cartOpen = useCart((s) => s.open);
  const [cartLoaded, setCartLoaded] = useState(false);
  useEffect(() => {
    if (cartOpen) setCartLoaded(true);
  }, [cartOpen]);
  const wishCount = useWishlist((s) => s.ids.length);
  const onAccount = usePathname().startsWith("/account");
  const [mounted, setMounted] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  useEffect(() => setMounted(true), []);

  return (
    <header className="border-b border-line bg-surface">
      <div className="container-page flex h-[72px] items-center gap-3 md:gap-3">
        {searchOpen ? (
          <div className="flex flex-1 items-center gap-2 md:hidden">
            <SearchBar categories={categories} />
            <button type="button" onClick={() => setSearchOpen(false)} className="text-sm font-semibold">Close</button>
          </div>
        ) : (
          <Link href="/" className="shrink-0" aria-label="Freya Trading home">
            <Logo className="h-7 sm:h-9" />
          </Link>
        )}
        <div className="hidden flex-1 md:block">
          <SearchBar categories={categories} />
        </div>
        <div className={searchOpen ? "hidden" : "ml-auto flex items-center gap-2 md:ml-0 md:gap-3"}>
          <button type="button" aria-label="Search" onClick={() => setSearchOpen(true)} className="rounded-lg p-2 hover:bg-black/5 md:hidden">
            <MagnifyingGlass size={20} />
          </button>
          <ThemeToggle />
          {onAccount ? (
            <Link href="/account/orders" className="hidden items-center gap-2 whitespace-nowrap text-sm font-semibold sm:flex" aria-label={`Account: ${MOCK_USER.name}`}>
              <span className="flex size-8 items-center justify-center rounded-full bg-strong text-xs font-bold text-white">{MOCK_USER.initials}</span>
              {MOCK_USER.name}
            </Link>
          ) : (
            <Link href="/coming-soon" className="hidden items-center gap-1.5 whitespace-nowrap text-sm font-semibold hover:text-brand sm:flex">
              <UserCircle size={20} aria-hidden="true" />
              {t.header.signIn}
            </Link>
          )}
          <Link href="/wishlist" aria-label={`${t.header.wishlist}${mounted ? `, ${wishCount} items` : ""}`} className="relative rounded-lg p-2 hover:bg-black/5">
            <Heart size={20} />
            {mounted && wishCount > 0 && <span className="absolute right-0 top-0 flex size-4 items-center justify-center rounded-full bg-brand text-[10px] font-bold text-white">{wishCount}</span>}
          </Link>
          <button type="button" data-cart-button onClick={() => setOpen(true)} className="flex h-10 items-center gap-2 rounded-control bg-strong px-3 text-sm font-semibold text-white hover:bg-slate-deep md:px-4" aria-label={`${t.header.cart}${mounted ? `, ${cartCount} items` : ""}`}>
            <ShoppingCartSimple size={20} aria-hidden="true" />
            <span className="hidden sm:inline">{t.header.cart}</span>
            {mounted && cartCount > 0 && <span key={cartCount} className="badge-pop flex size-5 items-center justify-center rounded-full bg-brand text-[11px] font-bold">{cartCount}</span>}
          </button>
        </div>
      </div>
      {cartLoaded && <MiniCart />}
    </header>
  );
}
