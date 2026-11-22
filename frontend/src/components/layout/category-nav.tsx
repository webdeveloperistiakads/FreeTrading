"use client";

import Link from "next/link";
import { useState } from "react";
import { Menu, Zap } from "lucide-react";
import { getIcon, tintClass } from "@/components/ui/icon-map";
import { useEscape } from "@/components/ui/overlays";
import { t } from "@/lib/messages";
import { cn } from "@/lib/utils";
import type { Category } from "@/types";

export function CategoryNav({ categories }: { categories: Category[] }) {
  const [open, setOpen] = useState(false);
  useEscape(() => setOpen(false), open);
  const nav = categories.filter((c) => c.showInNav);

  return (
    <div className="relative border-b border-line bg-surface">
      <div className="container-page flex h-12 items-center gap-2">
        <button
          type="button"
          aria-expanded={open}
          aria-controls="mega-menu"
          onClick={() => setOpen((o) => !o)}
          className="flex h-9 shrink-0 items-center gap-2 rounded-full bg-ink px-4 text-[13px] font-semibold text-white"
        >
          <Menu size={15} aria-hidden="true" />
          {t.nav.all}
        </button>
        <nav aria-label="Categories" className="no-scrollbar flex flex-1 items-center gap-1 overflow-x-auto">
          {nav.map((c) => (
            <Link key={c.slug} href={`/c/${c.slug}`} className="whitespace-nowrap rounded-full px-3 py-1.5 text-[13px] font-medium text-ink hover:bg-black/5">
              {c.name}
            </Link>
          ))}
        </nav>
        <Link href="/flash-sale" className="flex shrink-0 items-center gap-1 text-[13px] font-bold text-brand">
          <Zap size={15} className="fill-brand" aria-hidden="true" />
          {t.nav.flash}
        </Link>
      </div>
      {open && (
        <div id="mega-menu" className="absolute inset-x-0 top-full z-40 border-b border-line bg-surface shadow-float">
          <div className="container-page grid grid-cols-2 gap-2 py-5 sm:grid-cols-3 lg:grid-cols-4">
            {categories.map((c) => {
              const Icon = getIcon(c.icon);
              return (
                <Link key={c.slug} href={`/c/${c.slug}`} onClick={() => setOpen(false)} className="flex items-center gap-3 rounded-card p-2.5 hover:bg-page">
                  <span className={cn("flex size-10 items-center justify-center rounded-full", tintClass[c.tint])}>
                    <Icon size={20} strokeWidth={1.5} aria-hidden="true" />
                  </span>
                  <span className="text-sm font-semibold">{c.name}</span>
                </Link>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
