"use client";

import { useCallback } from "react";
import { addToCartWithFeedback } from "@/lib/cart-actions";
import type { Product } from "@/types";

/** The one hook for every Add to cart button: guests get the "Log in to continue" pop-up, then the item is added. */
export function useAddToCart() {
  return useCallback((product: Product, opts?: { variantId?: string; qty?: number; source?: Element | null }) => void addToCartWithFeedback(product, opts), []);
}
