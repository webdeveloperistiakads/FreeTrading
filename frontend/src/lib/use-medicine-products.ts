"use client";

import { useEffect, useState } from "react";
import { apiEnabled } from "@/lib/api/client";
import { fetchMedicines } from "@/lib/api/catalog";
import type { Product } from "@/types";

/** Where a medicine stands in the server's best-seller order. Unknown or not loaded yet: at the end,
 * so the list keeps its own order and no sales figure is ever made up. */
export function salesRank(products: Map<string, Product> | null): (slug: string) => number {
  const order = new Map([...(products?.keys() ?? [])].map((slug, i) => [slug, i]));
  return (slug) => order.get(slug) ?? order.size;
}

/** The price the shop charges; the built-in one until it has loaded. */
export const priceOf = (products: Map<string, Product> | null, medicine: { slug: string; price: number }) =>
  products?.get(medicine.slug)?.price ?? medicine.price;

let cache: Promise<Map<string, Product>> | null = null;

function load(): Promise<Map<string, Product>> {
  cache ??= fetchMedicines()
    .then((list) => new Map(list.map((p) => [p.slug, p])))
    .catch((error) => {
      cache = null;
      throw error;
    });
  return cache;
}

/**
 * The shop's real medicine products by slug (id, variant, price, stock). The pharmacy screens keep their
 * own descriptions (generic name, pack, maker) and take everything that is bought from here.
 * null while loading, or when the server cannot be reached.
 */
export function useMedicineProducts(): Map<string, Product> | null {
  const [products, setProducts] = useState<Map<string, Product> | null>(null);
  useEffect(() => {
    if (!apiEnabled) return;
    let live = true;
    load().then(
      (map) => live && setProducts(map),
      (error) => console.warn("Medicine products could not be loaded", error),
    );
    return () => {
      live = false;
    };
  }, []);
  return products;
}
