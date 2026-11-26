"use client";

import { useEffect, useState } from "react";
import { getProductsByIds } from "@/lib/api";
import { toPath } from "@/lib/api/catalog";
import { useCart } from "@/lib/stores";
import type { CartLine } from "@/lib/pricing";
import type { CartItem, Product } from "@/types";

/** The product shown for a cart line: the shop's card, with the price and variant the cart really has. */
function lineProduct(item: CartItem, card: Product | undefined): Product {
  const info = item.line!;
  const image = card?.images?.[0] ?? toPath(info.image);
  const base: Product = card ?? {
    id: item.productId,
    slug: info.slug,
    title: info.title,
    categorySlug: "",
    sellerSlug: info.sellerSlug,
    price: info.price,
    rating: 0,
    reviewCount: 0,
    questionCount: 0,
    returnDays: 7,
    cod: true,
    tint: "sand",
    createdAt: "",
  };
  return {
    ...base,
    title: info.title,
    price: info.price,
    oldPrice: base.oldPrice && base.oldPrice > info.price ? base.oldPrice : undefined,
    sellerSlug: info.sellerSlug,
    rx: info.needsPrescription || undefined,
    images: image ? [image, ...(base.images?.slice(1) ?? [])] : undefined,
    variants: item.variantId ? [{ id: item.variantId, label: info.variantName }] : undefined,
  };
}

/** Cart items joined with product data. `ready` is false until the server cart and the products arrived. */
export function useCartLines() {
  const items = useCart((s) => s.items);
  const status = useCart((s) => s.status);
  const [cards, setCards] = useState<{ ids: string; products: Product[] } | null>(null);
  const ids = [...new Set(items.map((i) => i.productId))].sort().join(",");

  useEffect(() => {
    let live = true;
    void getProductsByIds(ids ? ids.split(",") : []).then((products) => {
      if (live) setCards({ ids, products });
    });
    return () => {
      live = false;
    };
  }, [ids]);

  const lines: CartLine[] = items.flatMap((item) =>
    item.line ? [{ item, product: lineProduct(item, cards?.products.find((p) => p.id === item.productId)) }] : [],
  );
  const ready = (status === "ready" || status === "error") && cards !== null;

  return { lines, ready };
}
