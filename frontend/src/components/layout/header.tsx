"use client";

import "@/components/forms/forms.css";
import { usePathname } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import { useAuthStore } from "@/lib/auth/store";
import { requireAuth } from "@/lib/auth/gate";
import { useEffect, useState } from "react";
import { Heart, MagnifyingGlass, ShoppingCartSimple } from "@/components/ui/icons";
import { Logo } from "@/components/brand/Logo";
import { SearchBar } from "@/components/layout/search-bar";
import { ThemeSwitch } from "@/components/theme/ThemeSwitch";
import { AccountMenu } from "@/components/layout/account-menu";
import { useCart, useWishlist } from "@/lib/stores";
import { t } from "@/lib/messages";
import type { Category } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

export function Header({ categories }: { categories: Category[] }) {
  const cartCount = useCart((s) => s.items.reduce((n, i) => n + i.qty, 0));
  const wishCount = useWishlist((s) => s.ids.length);
  const user = useAuthStore((s) => s.user);
  const authStatus = useAuthStore((s) => s.status);
  const pathname = usePathname();
  const [mounted, setMounted] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  useEffect(() => setMounted(true), []);

  return (
    <header className="relative z-30 border-b border-line bg-surface">
      <div className="container-page header-row flex min-h-[4.5rem] flex-wrap items-center gap-x-3 md:gap-x-6">
        {searchOpen ? (
          <div className="flex flex-1 items-center gap-2 md:hidden">
            <SearchBar categories={categories} listId="search-results-mobile" />
            <LiquidButton variant="soft" bare size="none" onClick={() => setSearchOpen(false)} className="h-9 px-3 text-sm">Close</LiquidButton>
          </div>
        ) : (
          <Link href="/" className="shrink-0" aria-label="Freya Trading home">
            <Logo size="md" />
          </Link>
        )}
        <div className="header-search hidden flex-1 md:mx-auto md:block md:max-w-[34rem]">
          <SearchBar categories={categories} listId="search-results-desktop" />
        </div>
        <div className={searchOpen ? "hidden" : "ml-auto flex items-center gap-2.5"}>
          <LiquidButton variant="icon" bare aria-label="Search" onClick={() => setSearchOpen(true)} className="md:hidden">
            <MagnifyingGlass size="1.25rem" />
          </LiquidButton>
          <ThemeSwitch />
          {authStatus === "loading" ? <span className="hidden h-10 w-32 sm:block" aria-hidden="true" /> : user ? <AccountMenu /> : (
            <div className="flex items-center gap-1.5">
              <Link href={pathname === "/" ? "/login" : `/login?next=${encodeURIComponent(pathname)}`} className="ff-btn ff-btn-ghost !h-9 !px-3 !text-[0.8125rem] max-sm:hidden">Log in</Link>
              <Link href={pathname === "/" ? "/signup" : `/signup?next=${encodeURIComponent(pathname)}`} className="ff-btn ff-btn-primary !h-9 !px-3.5 !text-[0.8125rem]">Sign up</Link>
            </div>
          )}
          <LiquidButton asChild variant="icon" bare className="size-9">
            <Link href="/wishlist" onClick={(e) => { if (!user) { e.preventDefault(); requireAuth({ type: "wishlist" }); } }} aria-label={`${t.header.wishlist}${mounted ? `, ${wishCount} items` : ""}`}>
            <Heart size="1.25rem" />
            {mounted && wishCount > 0 && <span className="absolute right-0 top-0 flex size-4 items-center justify-center rounded-full bg-brand text-[0.625rem] font-bold text-white">{wishCount}</span>}
            </Link>
          </LiquidButton>
          <LiquidButton asChild variant="dark" size="none" className="h-10 gap-2 px-3 text-sm md:px-3">
            <Link href="/cart" onClick={(e) => { if (!user) { e.preventDefault(); requireAuth({ type: "open_cart" }); } }} data-cart-button aria-label={`${t.header.cart}${mounted ? `, ${cartCount} items` : ""}`}>
            <ShoppingCartSimple size="1.25rem" aria-hidden="true" />
            <span className="hidden sm:inline">{t.header.cart}</span>
            {mounted && user && cartCount > 0 && <span key={cartCount} className="badge-pop flex size-5 items-center justify-center rounded-full bg-brand text-[0.6875rem] font-bold">{cartCount}</span>}
            </Link>
          </LiquidButton>
        </div>
      </div>
    </header>
  );
}
