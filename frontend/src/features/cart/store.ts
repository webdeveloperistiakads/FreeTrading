'use client';

import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { CART_MAX_QTY_PER_ITEM, CART_STORAGE_KEY } from '@/lib/constants';

export interface GuestCartItem {
  product_id: number;
  slug: string;
  title: string;
  image: string;
  price: number;
  store_slug: string;
  qty: number;
}

interface CartState {
  items: GuestCartItem[];
  add: (item: Omit<GuestCartItem, 'qty'>) => void;
}

export const useCartStore = create<CartState>()(
  persist(
    (set) => ({
      items: [],
      add: (item) =>
        set((state) => {
          const existing = state.items.find((line) => line.product_id === item.product_id);
          if (!existing) return { items: [...state.items, { ...item, qty: 1 }] };
          return {
            items: state.items.map((line) =>
              line === existing ? { ...line, qty: Math.min(line.qty + 1, CART_MAX_QTY_PER_ITEM) } : line,
            ),
          };
        }),
    }),
    {
      name: CART_STORAGE_KEY,
      storage: createJSONStorage(() => window.localStorage),
      // Server HTML always renders an empty cart; reading storage after mount keeps hydration clean.
      skipHydration: true,
    },
  ),
);

export function selectItemCount(state: CartState): number {
  return state.items.reduce((total, line) => total + line.qty, 0);
}

