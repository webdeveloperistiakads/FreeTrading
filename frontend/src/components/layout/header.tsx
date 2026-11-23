"use client";

import { Link } from "@/lib/view-transitions";
import { usePathname } from "next/navigation";
import { MOCK_USER } from "@/lib/api";
import { useEffect, useState } from "react";
import { Heart, MagnifyingGlass, ShoppingCartSimple, UserCircle } from "@/components/ui/icons";
import { Logo } from "@/components/ui/logo";
import { SearchBar } from "@/components/layout/search-bar";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { useCart, useWishlist } from "@/lib/stores";
import { t } from "@/lib/messages";
import type { Category } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

export function Header({ categories }: { categories: Category[] }) {
  const cartCount = useCart((s) => s.items.reduce((n, i) => n + i.qty, 0));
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
            <SearchBar categories={categories} listId="search-results-mobile" />
            <LiquidButton variant="soft" bare size="none" onClick={() => setSearchOpen(false)} className="h-9 px-3 text-sm">Close</LiquidButton>
          </div>
        ) : (
          <Link href="/" className="shrink-0" aria-label="Freya Trading home">
            <Logo className="h-7 sm:h-9" />
          </Link>
        )}
        <div className="hidden flex-1 md:block">
          <SearchBar categories={categories} listId="search-results-desktop" />
        </div>
        <div className={searchOpen ? "hidden" : "ml-auto flex items-center gap-2 md:ml-0"}>
          <LiquidButton variant="icon" bare aria-label="Search" onClick={() => setSearchOpen(true)} className="md:hidden">
            <MagnifyingGlass size={20} />
          </LiquidButton>
          <ThemeToggle />
          {onAccount ? (
            <LiquidButton asChild variant="soft" bare size="none" className="hidden h-10 gap-2 whitespace-nowrap px-2 text-sm sm:inline-flex">
              <Link href="/account/orders" aria-label={`Account: ${MOCK_USER.name}`}>
                <span className="flex size-8 items-center justify-center rounded-full bg-strong text-xs font-bold text-white">{MOCK_USER.initials}</span>
                {MOCK_USER.name}
              </Link>
            </LiquidButton>
          ) : (
            <LiquidButton asChild variant="soft" bare size="none" className="hidden h-10 gap-1.5 whitespace-nowrap px-1.5 text-sm sm:inline-flex">
              <Link href="/coming-soon">
                <UserCircle size={20} aria-hidden="true" />
                {t.header.signIn}
              </Link>
            </LiquidButton>
          )}
          <LiquidButton asChild variant="icon" bare className="size-9">
            <Link href="/wishlist" aria-label={`${t.header.wishlist}${mounted ? `, ${wishCount} items` : ""}`}>
            <Heart size={20} />
            {mounted && wishCount > 0 && <span className="absolute right-0 top-0 flex size-4 items-center justify-center rounded-full bg-brand text-[10px] font-bold text-white">{wishCount}</span>}
            </Link>
          </LiquidButton>
          <LiquidButton asChild variant="dark" size="none" className="h-10 gap-2 px-3 text-sm md:px-3">
            <Link href="/cart" data-cart-button aria-label={`${t.header.cart}${mounted ? `, ${cartCount} items` : ""}`}>
            <ShoppingCartSimple size={20} aria-hidden="true" />
            <span className="hidden sm:inline">{t.header.cart}</span>
            {mounted && cartCount > 0 && <span key={cartCount} className="badge-pop flex size-5 items-center justify-center rounded-full bg-brand text-[11px] font-bold">{cartCount}</span>}
            </Link>
          </LiquidButton>
        </div>
      </div>
    </header>
  );
}
