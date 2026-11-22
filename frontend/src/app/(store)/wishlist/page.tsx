"use client";

import { useEffect, useState } from "react";
import { getProductsByIds, getSellers } from "@/lib/api";
import { useWishlist } from "@/lib/stores";
import { ProductCard } from "@/components/product/product-card";
import { ButtonLink } from "@/components/ui/button";
import { Reveal } from "@/components/ui/reveal";
import { Breadcrumb } from "@/components/ui/overlays";
import { EmptyState, ProductCardSkeleton } from "@/components/ui/primitives";
import { Heart } from "@/components/ui/icons";
import type { Product, Seller } from "@/types";

export default function WishlistPage() {
  const ids = useWishlist((s) => s.ids);
  const [items, setItems] = useState<Product[] | null>(null);
  const [sellers, setSellers] = useState<Seller[]>([]);

  useEffect(() => {
    void getSellers().then(setSellers);
  }, []);
  useEffect(() => {
    let live = true;
    void getProductsByIds(ids).then((p) => live && setItems(p));
    return () => {
      live = false;
    };
  }, [ids]);

  return (
    <div className="container-page space-y-6 py-6">
      <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Wishlist" }]} />
      <h1 className="title-in flex items-center gap-2 text-[34px] md:text-[40px]"><Heart size={34} weight="duotone" className="text-brand" aria-hidden="true" /> Wishlist</h1>
      {items === null ? (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">{Array.from({ length: 5 }, (_, i) => <ProductCardSkeleton key={i} />)}</div>
      ) : items.length === 0 ? (
        <EmptyState title="Your wishlist is empty" body="Tap the heart on any product to save it here." action={<ButtonLink href="/">Start shopping</ButtonLink>} />
      ) : (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
          {items.map((p, i) => <Reveal key={p.id} index={i} stagger={0.03} max={12} y={14} className="h-full"><ProductCard product={p} seller={sellers.find((s) => s.slug === p.sellerSlug)} /></Reveal>)}
        </div>
      )}
    </div>
  );
}
