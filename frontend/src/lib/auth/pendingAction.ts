"use client";

import { useCart, useWishlist } from "@/lib/stores";
import { useToast } from "@/components/ui/overlays";
import type { PendingAction } from "./types";

const KEY = "freya-pending";

export function savePending(a: PendingAction) {
  try { sessionStorage.setItem(KEY, JSON.stringify(a)); } catch { /* private mode */ }
}
export function readPending(): PendingAction | null {
  try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null") as PendingAction | null; } catch { return null; }
}
export function clearPending() {
  try { sessionStorage.removeItem(KEY); } catch { /* ignore */ }
}

export interface PendingResult { action: PendingAction; redirect?: string; addedToCart?: boolean }

/** Runs the saved action once (add the item, save to wishlist, or tell the caller where to go) and clears it. */
export function runPending(): PendingResult | null {
  const a = readPending();
  if (!a) return null;
  clearPending();
  const toast = useToast.getState();
  const qty = a.qty ?? 1;
  switch (a.type) {
    case "add_to_cart":
      if (a.productId) {
        void useCart.getState().add({ productId: a.productId, variantId: a.variantId, qty }).then((r) => {
          if (!r.ok) toast.push(r.message, "error");
          else toast.pushRich({ title: "Added to cart", body: a.preview?.title, image: a.preview?.image, actions: [{ label: "View cart", href: "/cart", primary: true }, { label: "Keep shopping" }] });
        });
      }
      return { action: a, addedToCart: true };
    case "buy_now":
      if (a.productId) {
        void useCart.getState().add({ productId: a.productId, variantId: a.variantId, qty }).then((r) => {
          if (!r.ok) toast.push(r.message, "error");
        });
      }
      return { action: a, redirect: "/checkout" };
    case "order":
      return { action: a };
    case "checkout":
      return { action: a, redirect: "/checkout" };
    case "open_cart":
      return { action: a, redirect: "/cart" };
    case "wishlist":
      if (!a.productId) return { action: a, redirect: "/wishlist" };
      if (!useWishlist.getState().ids.includes(a.productId)) useWishlist.getState().toggle(a.productId);
      toast.push("Saved to your wishlist");
      return { action: a };
  }
}
