"use client";

import { requireAuth } from "@/lib/auth/gate";
import { flyToCart } from "@/lib/motion";
import { maxQty } from "@/lib/pricing";
import { useCart } from "@/lib/stores";
import { useToast } from "@/components/ui/overlays";
import type { Product } from "@/types";

/**
 * The one way to add to the cart from anywhere: the photo flies to the header Cart button, the badge pops (it is keyed
 * on the count), and a small toast at the top right offers "View cart" and "Keep shopping".
 */
export function addToCartWithFeedback(product: Product, opts: { variantId?: string; qty?: number; source?: Element | null } = {}) {
  const qty = opts.qty ?? 1;
  // Guests log in first (pop-up over this page); the item is added automatically afterwards.
  if (!requireAuth({ type: "add_to_cart", productId: product.id, variantId: opts.variantId, qty, preview: { title: product.title, image: product.images?.[0], price: product.price } })) return;
  flyToCart(opts.source ?? null);
  useCart.getState().add({ productId: product.id, variantId: opts.variantId, qty }, maxQty(product));
  useToast.getState().pushRich({
    title: "Added to cart",
    body: product.title,
    image: product.images?.[0],
    actions: [
      { label: "View cart", href: "/cart", primary: true },
      { label: "Keep shopping" },
    ],
  });
}
