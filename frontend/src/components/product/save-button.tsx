"use client";

import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/overlays";
import { Heart } from "@/components/ui/icons";
import { requireAuth } from "@/lib/auth/gate";
import { useWishlist } from "@/lib/stores";
import type { Product } from "@/types";

/** "Save to wishlist" on the product page. Guests are asked to log in first. */
export function SaveButton({ product }: { product: Product }) {
  const saved = useWishlist((s) => s.ids.includes(product.id));
  const toggle = useWishlist((s) => s.toggle);
  const push = useToast((s) => s.push);
  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      aria-pressed={saved}
      onClick={() => {
        if (!requireAuth({ type: "wishlist", productId: product.id, preview: { title: product.title, image: product.images?.[0] } })) return;
        toggle(product.id);
        push(saved ? "Removed from wishlist" : "Saved to wishlist");
      }}
    >
      <Heart size="1.125rem" weight={saved ? "fill" : "regular"} aria-hidden="true" />
      {saved ? "Saved to wishlist" : "Save to wishlist"}
    </Button>
  );
}
