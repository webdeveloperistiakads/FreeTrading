"use client";

import { apiEnabled } from "@/lib/api/client";
import { addToWishlist, fetchWishlist, removeFromWishlist } from "@/lib/api/engagement";
import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { CartItem } from "@/types";
import type { Zone } from "@/lib/pricing";
import { addCartItem, clearCart, fetchCart, removeCartItem, updateCartItem } from "@/lib/api/cart";
import { fetchProductsByIds, isApiId } from "@/lib/api/catalog";
import { useAuthStore } from "@/lib/auth/store";
import { useToast } from "@/components/ui/overlays";

/** A cart line is one variant. Old saved entries without a variant fall back to the product id. */
export const lineKey = (i: Pick<CartItem, "productId" | "variantId">) => i.variantId ?? i.productId;

export type CartResult = { ok: true } | { ok: false; message: string };

interface CartState {
  /** The server's cart (login needed). Not kept in the browser. */
  items: CartItem[];
  /** "ready" once the server cart has arrived, or at once for a guest (an empty cart). */
  status: "idle" | "loading" | "ready" | "error";
  /** "Saved for later" list (moved out of the cart, still in the browser). */
  saved: CartItem[];
  /** Line keys the shopper unticked in the cart: they stay in the cart but are not checked out. */
  unselected: string[];
  /** A voucher code applied in the cart, carried over to checkout. */
  voucher: string | null;
  load: () => Promise<void>;
  /** Forget the cart on this screen (log out). The server keeps it. */
  reset: () => void;
  add: (item: CartItem, maxQty?: number) => Promise<CartResult>;
  setQty: (key: string, qty: number) => Promise<CartResult>;
  remove: (key: string) => Promise<CartResult>;
  removeMany: (keys: string[]) => Promise<CartResult>;
  /** Put an item back (Undo). The server keeps its own order, so the place is not restored. */
  insertAt: (item: CartItem, index: number) => Promise<CartResult>;
  clear: () => Promise<CartResult>;
  saveForLater: (key: string) => Promise<CartResult>;
  moveToCart: (key: string) => Promise<CartResult>;
  removeSaved: (key: string) => void;
  toggleSelect: (key: string) => void;
  setAllSelected: (selected: boolean) => void;
  setVoucher: (code: string | null) => void;
}

/* Cart calls run one after another, so quick clicks cannot overtake each other. */
let queue: Promise<unknown> = Promise.resolve();
let waiting = 0;
function enqueue<T>(job: () => Promise<T>): Promise<T> {
  waiting += 1;
  const run = queue.then(job).finally(() => {
    waiting -= 1;
  });
  queue = run.catch(() => undefined);
  return run;
}
/** Resolves when every cart change asked for so far has reached the server. */
export const cartSettled = () => queue.then(() => undefined);

const failure = (error: unknown): CartResult => ({ ok: false, message: error instanceof Error ? error.message : "Something went wrong." });

export const useCart = create<CartState>()(
  persist(
    (set, get) => {
      /** Take the server's answer, unless newer changes are still on their way. */
      const apply = (items: CartItem[]) => {
        if (waiting <= 1) set({ items, status: "ready" });
      };
      /** One change: call the server; on failure say why and show what the server really has. */
      const change = (job: () => Promise<CartItem[] | null>, quiet = false): Promise<CartResult> =>
        enqueue(async () => {
          try {
            const items = await job();
            if (items) apply(items);
            return { ok: true } as CartResult;
          } catch (error) {
            try {
              set({ items: await fetchCart(), status: "ready" });
            } catch {
              /* offline: keep what is on screen */
            }
            const result = failure(error);
            if (!quiet && !result.ok) useToast.getState().push(result.message, "error");
            return result;
          }
        });
      const find = (key: string) => get().items.find((i) => lineKey(i) === key);
      /** The variant to add: the chosen one, or the product's default (looked up when unknown). */
      const variantOf = async (item: CartItem): Promise<string> => {
        if (item.variantId && isApiId(item.variantId)) return item.variantId;
        if (isApiId(item.productId)) {
          const [product] = await fetchProductsByIds([item.productId]);
          if (product?.defaultVariantId) return product.defaultVariantId;
        }
        throw new Error("This product cannot be added to the cart right now.");
      };

      return {
        items: [],
        status: "idle",
        saved: [],
        unselected: [],
        voucher: null,
        load: () =>
          enqueue(async () => {
            set((s) => ({ status: s.status === "ready" ? "ready" : "loading" }));
            try {
              set({ items: await fetchCart(), status: "ready" });
            } catch (error) {
              console.warn("The cart could not be loaded", error);
              set({ status: "error" });
            }
          }),
        reset: () => set({ items: [], status: "ready" }),
        add: (item) => change(async () => addCartItem(await variantOf(item), item.qty), true),
        setQty: (key, qty) => {
          const next = Math.max(1, qty);
          set((s) => ({ items: s.items.map((i) => (lineKey(i) === key ? { ...i, qty: next } : i)) }));
          return change(async () => {
            const found = find(key);
            return found?.line ? updateCartItem(found.line.itemId, next) : null;
          });
        },
        remove: (key) => {
          const found = find(key);
          set((s) => ({ items: s.items.filter((i) => lineKey(i) !== key), unselected: s.unselected.filter((u) => u !== key) }));
          return change(async () => (found?.line ? removeCartItem(found.line.itemId) : null));
        },
        removeMany: async (keys) => {
          const results = await Promise.all(keys.map((key) => get().remove(key)));
          return results.find((r) => !r.ok) ?? { ok: true };
        },
        insertAt: (item) => change(async () => addCartItem(await variantOf(item), item.qty)),
        clear: () => {
          set({ items: [], unselected: [], voucher: null });
          return change(clearCart);
        },
        saveForLater: async (key) => {
          const it = find(key);
          if (!it) return { ok: true };
          const result = await get().remove(key);
          if (result.ok) set((s) => ({ saved: [it, ...s.saved.filter((x) => lineKey(x) !== key)] }));
          return result;
        },
        moveToCart: async (key) => {
          const it = get().saved.find((i) => lineKey(i) === key);
          if (!it) return { ok: true };
          const result = await get().insertAt(it, 0);
          if (result.ok) set((s) => ({ saved: s.saved.filter((i) => lineKey(i) !== key), unselected: s.unselected.filter((u) => u !== key) }));
          return result;
        },
        removeSaved: (key) => set((s) => ({ saved: s.saved.filter((i) => lineKey(i) !== key) })),
        toggleSelect: (key) =>
          set((s) => ({ unselected: s.unselected.includes(key) ? s.unselected.filter((u) => u !== key) : [...s.unselected, key] })),
        setAllSelected: (selected) => set((s) => ({ unselected: selected ? [] : s.items.map(lineKey) })),
        setVoucher: (voucher) => set({ voucher }),
      };
    },
    {
      name: "ft-cart",
      version: 1,
      // Version 0 kept the whole cart here with made-up ids: only the voucher carries over.
      migrate: (old) => ({ saved: [], unselected: [], voucher: (old as { voucher?: string | null } | undefined)?.voucher ?? null }),
      partialize: (s) => ({ saved: s.saved, unselected: s.unselected, voucher: s.voucher }),
    },
  ),
);

// The cart follows the login: load it when someone logs in, forget it when they log out.
// Staff-only accounts have no cart (the server would refuse it), so it is not asked for.
export const canShop = (user: { roles?: string[] }) => !user.roles || user.roles.includes("customer");
if (typeof window !== "undefined") {
  useAuthStore.subscribe((now, before) => {
    if (now.status === before.status && now.user?.id === before.user?.id) return;
    if (now.user && canShop(now.user)) void useCart.getState().load();
    else if (now.user || now.status === "guest") useCart.getState().reset();
  });
  const { user, status } = useAuthStore.getState();
  if (user && canShop(user)) void useCart.getState().load();
  else if (user || status === "guest") useCart.getState().reset();
}

interface WishlistState {
  ids: string[];
  toggle: (id: string) => void;
  /** Save it (does nothing when it is already saved). */
  save: (id: string) => void;
  /** After login: what the server holds. */
  load: () => Promise<void>;
  reset: () => void;
}

/**
 * The hearts. With the backend, the account's wishlist is the truth (the browser keeps a copy so the
 * hearts are right at once); a change shows immediately and is undone if the server refuses it.
 * Without a backend (demo data) it lives in the browser only.
 */
export const useWishlist = create<WishlistState>()(
  persist(
    (set, get) => {
      const change = (id: string, saved: boolean) => {
        const before = get().ids;
        set({ ids: saved ? [id, ...before.filter((x) => x !== id)] : before.filter((x) => x !== id) });
        if (!apiEnabled || !isApiId(id)) return;
        void (saved ? addToWishlist(id) : removeFromWishlist(id))
          .then((w) => set({ ids: w.ids }))
          .catch((e: unknown) => {
            set({ ids: before });
            useToast.getState().push(e instanceof Error ? e.message : "The wishlist could not be saved.", "error");
          });
      };
      return {
        ids: [],
        toggle: (id) => change(id, !get().ids.includes(id)),
        save: (id) => change(id, true),
        load: async () => {
          if (!apiEnabled) return;
          try {
            set({ ids: (await fetchWishlist()).ids });
          } catch {
            /* keep what the browser has */
          }
        },
        reset: () => { if (apiEnabled) set({ ids: [] }); },
      };
    },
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
