"use client";

import { useEffect, useState } from "react";
import { getProductsByIds } from "@/lib/api";
import { useCart } from "@/lib/stores";
import type { CartLine } from "@/lib/pricing";

/** Cart items joined with product data. `ready` is false until the store has hydrated and products loaded. */
export function useCartLines() {
  const items = useCart((s) => s.items);
  const [lines, setLines] = useState<CartLine[]>([]);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let live = true;
    void getProductsByIds(items.map((i) => i.productId)).then((products) => {
      if (!live) return;
      setLines(items.flatMap((item) => {
        const product = products.find((p) => p.id === item.productId);
        return product ? [{ item, product }] : [];
      }));
      setReady(true);
    });
    return () => {
      live = false;
    };
  }, [items]);

  return { lines, ready };
}
