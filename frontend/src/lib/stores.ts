"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { CartItem } from "@/types";
import type { Zone } from "@/lib/pricing";

interface CartState {
  items: CartItem[];
  /** "Saved for later" list (moved out of the cart, still in the browser). */
  saved: CartItem[];
  /** Product ids the shopper unticked in the cart: they stay in the cart but are not checked out. */
  unselected: string[];
  /** A voucher code applied in the cart, carried over to checkout. */
  voucher: string | null;
  add: (item: CartItem, maxQty?: number) => void;
  setQty: (productId: string, qty: number) => void;
  remove: (productId: string) => void;
  removeMany: (productIds: string[]) => void;
  /** Put an item back where it was (Undo). */
  insertAt: (item: CartItem, index: number) => void;
  clear: () => void;
  saveForLater: (productId: string) => void;
  moveToCart: (productId: string) => void;
  removeSaved: (productId: string) => void;
  toggleSelect: (productId: string) => void;
  setAllSelected: (selected: boolean) => void;
  setVoucher: (code: string | null) => void;
}

export const useCart = create<CartState>()(
  persist(
    (set) => ({
      items: [],
      saved: [],
      unselected: [],
      voucher: null,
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
      removeMany: (ids) => set((s) => ({ items: s.items.filter((i) => !ids.includes(i.productId)), unselected: s.unselected.filter((u) => !ids.includes(u)) })),
      insertAt: (item, index) =>
        set((s) => {
          if (s.items.some((i) => i.productId === item.productId)) return s;
          const items = [...s.items];
          items.splice(Math.min(index, items.length), 0, item);
          return { items };
        }),
      clear: () => set({ items: [], unselected: [], voucher: null }),
      saveForLater: (productId) =>
        set((s) => {
          const it = s.items.find((i) => i.productId === productId);
          if (!it) return s;
          return { items: s.items.filter((i) => i !== it), saved: [it, ...s.saved.filter((x) => x.productId !== productId)] };
        }),
      moveToCart: (productId) =>
        set((s) => {
          const it = s.saved.find((i) => i.productId === productId);
          if (!it) return s;
          const inCart = s.items.some((i) => i.productId === productId);
          return { saved: s.saved.filter((i) => i !== it), items: inCart ? s.items : [...s.items, it], unselected: s.unselected.filter((u) => u !== productId) };
        }),
      removeSaved: (productId) => set((s) => ({ saved: s.saved.filter((i) => i.productId !== productId) })),
      toggleSelect: (productId) =>
        set((s) => ({ unselected: s.unselected.includes(productId) ? s.unselected.filter((u) => u !== productId) : [...s.unselected, productId] })),
      setAllSelected: (selected) => set((s) => ({ unselected: selected ? [] : s.items.map((i) => i.productId) })),
      setVoucher: (voucher) => set({ voucher }),
    }),
    { name: "ft-cart", partialize: (s) => ({ items: s.items, saved: s.saved, unselected: s.unselected, voucher: s.voucher }) },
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

interface ZoneState {
  /** The delivery area the shopper chose. null = not chosen yet: the default comes from the district (see useDeliveryZone). */
  zone: Zone | null;
  setZone: (zone: Zone) => void;
}

const useZoneStore = create<ZoneState>()(persist((set) => ({ zone: null, setZone: (zone) => set({ zone }) }), { name: "ft-delivery-zone" }));

/**
 * The one delivery-area value shared by the cart and the checkout, saved in localStorage.
 * Until the shopper picks one, it follows their district (Dhaka = inside, anything else = outside).
 */
export function useDeliveryZone(): [Zone, (zone: Zone) => void] {
  const chosen = useZoneStore((s) => s.zone);
  const setZone = useZoneStore((s) => s.setZone);
  const district = useLocation((s) => s.district);
  return [chosen ?? (district.trim().toLowerCase() === "dhaka" ? "inside" : "outside"), setZone];
}
