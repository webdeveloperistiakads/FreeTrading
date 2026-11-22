"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { CartItem } from "@/types";

interface CartState {
  items: CartItem[];
  open: boolean;
  add: (item: CartItem, maxQty?: number) => void;
  setQty: (productId: string, qty: number) => void;
  remove: (productId: string) => void;
  clear: () => void;
  setOpen: (open: boolean) => void;
}

export const useCart = create<CartState>()(
  persist(
    (set) => ({
      items: [],
      open: false,
      add: (item, maxQty = 99) =>
        set((s) => {
          const found = s.items.find((i) => i.productId === item.productId && i.variantId === item.variantId);
          if (found) {
            return {
              items: s.items.map((i) => (i === found ? { ...i, qty: Math.min(maxQty, i.qty + item.qty) } : i)),
            };
          }
          return { items: [...s.items, { ...item, qty: Math.min(maxQty, item.qty) }] };
        }),
      setQty: (productId, qty) =>
        set((s) => ({ items: s.items.map((i) => (i.productId === productId ? { ...i, qty: Math.max(1, qty) } : i)) })),
      remove: (productId) => set((s) => ({ items: s.items.filter((i) => i.productId !== productId) })),
      clear: () => set({ items: [] }),
      setOpen: (open) => set({ open }),
    }),
    { name: "ft-cart", partialize: (s) => ({ items: s.items }) },
  ),
);

interface WishlistState {
  ids: string[];
  toggle: (id: string) => void;
}

export const useWishlist = create<WishlistState>()(
  persist(
    (set) => ({
      ids: [],
      toggle: (id) => set((s) => ({ ids: s.ids.includes(id) ? s.ids.filter((x) => x !== id) : [...s.ids, id] })),
    }),
    { name: "ft-wishlist" },
  ),
);

interface LocationState {
  district: string;
  area: string;
  set: (district: string, area: string) => void;
}

export const useLocation = create<LocationState>()(
  persist(
    (set) => ({ district: "Dhaka", area: "Uttara", set: (district, area) => set({ district, area }) }),
    { name: "ft-location" },
  ),
);
