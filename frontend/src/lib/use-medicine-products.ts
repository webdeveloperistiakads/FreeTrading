"use client";

import { useEffect, useState } from "react";
import { apiEnabled } from "@/lib/api/client";
import { fetchMedicines } from "@/lib/api/catalog";
import type { Product } from "@/types";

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
