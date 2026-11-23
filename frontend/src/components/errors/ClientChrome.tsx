"use client";

import { useEffect, useState } from "react";
import { UtilityBar } from "@/components/layout/utility-bar";
import { Header } from "@/components/layout/header";
import { CategoryNav } from "@/components/layout/category-nav";
import { Footer } from "@/components/layout/footer";
import { Logo } from "@/components/ui/logo";
import { getCategories } from "@/lib/api";
import type { Category } from "@/types";

/** The normal site header and footer for error boundaries, which are client components and cannot await data. */
export function ClientChrome({ children }: { children: React.ReactNode }) {
  const [categories, setCategories] = useState<Category[]>([]);
  useEffect(() => {
    let live = true;
    void getCategories().then((c) => live && setCategories(c)).catch(() => {});
    return () => {
      live = false;
    };
  }, []);
  return (
    <>
      <UtilityBar />
      <Header categories={categories} />
      <CategoryNav categories={categories} />
      <main id="main">{children}</main>
      <Footer />
    </>
  );
}

/** A slim logo bar for the states where the full site chrome would not work (offline, maintenance, a crash of the root layout). */
export function MinimalChrome({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header style={{ height: 64, display: "flex", alignItems: "center", padding: "0 max(16px, calc(50% - 600px))", borderBottom: "1px solid var(--border)", background: "var(--surface)" }}>
        {/* eslint-disable-next-line @next/next/no-html-link-for-pages -- global-error has no router, so this is a plain link */}
        <a href="/" aria-label="Freya Trading home"><Logo className="h-8" /></a>
      </header>
      <main id="main">{children}</main>
    </>
  );
}
