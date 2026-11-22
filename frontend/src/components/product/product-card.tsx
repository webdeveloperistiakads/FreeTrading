"use client";

import { Link } from "next-view-transitions";
import { useLayoutEffect, useRef } from "react";
import { Heart, Star } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import { discountPercent } from "@/lib/format";
import { Money, MoneyText } from "@/components/ui/money";
import { fmt, t } from "@/lib/messages";
import { site } from "@/config/site";
import { ProductImage } from "@/components/ui/product-image";
import { FloatCard } from "@/components/ui/float-card";
import { useWishlist } from "@/lib/stores";
import { useToast } from "@/components/ui/overlays";
import type { Product, Seller } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

interface Props {
  product: Product;
  seller?: Seller;
  variant?: "default" | "flash" | "mini";
}

/**
 * Shared-element transition: the photo the visitor clicks is tagged with the name product-<slug>, and the gallery image on the
 * product page carries the same name, so the browser morphs one into the other (and back on Back).
 * The tag is added only to the clicked card, because two elements may never share a view-transition-name at once.
 */
let claimed: string | null = null;
const tag = (el: HTMLElement, slug: string) => {
  el.style.setProperty("view-transition-name", `product-${slug}`);
  el.style.setProperty("view-transition-class", "product-img");
};
const untag = (el: HTMLElement) => {
  el.style.removeProperty("view-transition-name");
  el.style.removeProperty("view-transition-class");
};
function useSharedImage(slug: string) {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    let last: string | null = null;
    try {
      last = sessionStorage.getItem("ft-vt-last");
    } catch {}
    const el = ref.current;
    if (!el || last !== slug || claimed === slug) return;
    claimed = slug; // coming back to a list: the card we left from takes the name so the photo morphs home
    tag(el, slug);
    const id = setTimeout(() => {
      untag(el);
      claimed = null;
      try {
        sessionStorage.removeItem("ft-vt-last");
      } catch {}
    }, 1200);
    return () => clearTimeout(id);
  }, [slug]);
  const onClick = () => {
    if (ref.current) tag(ref.current, slug);
    try {
      sessionStorage.setItem("ft-vt-last", slug);
    } catch {}
  };
  return { ref, onClick };
}

function Price({ product, big }: { product: Product; big?: boolean }) {
  return (
    <div className="flex items-baseline gap-2">
      <Money amount={product.price} className={cn("font-bold text-ink", big ? "text-lg" : "text-base")} />
      {product.oldPrice && product.oldPrice > product.price && (
        <Money amount={product.oldPrice} className="text-xs text-muted line-through" />
      )}
    </div>
  );
}

function WishlistButton({ product }: { product: Product }) {
  const on = useWishlist((s) => s.ids.includes(product.id));
  const toggle = useWishlist((s) => s.toggle);
  const push = useToast((s) => s.push);
  return (
    <LiquidButton
      type="button"
      variant="icon"
      size="none"
      aria-pressed={on}
      aria-label={on ? "Remove from wishlist" : "Add to wishlist"}
      onClick={(e) => {
        e.preventDefault();
        toggle(product.id);
        push(on ? "Removed from wishlist" : "Saved to wishlist");
      }}
      className={cn("absolute right-2.5 top-2.5 size-8 bg-surface/90", on && "[--text:var(--brand)]")}
    >
      <Heart key={String(on)} size={18} weight={on ? "fill" : "regular"} className={cn(on && "heart-pop")} />
    </LiquidButton>
  );
}

export function ProductCard({ product, seller, variant = "default" }: Props) {
  const href = `/p/${product.slug}`;
  const off = discountPercent(product.price, product.oldPrice);
  const shared = useSharedImage(product.slug);

  if (variant === "mini") {
    return (
      <FloatCard seed={product.id} className="h-full" tilt={4}>
        <Link href={href} onClick={shared.onClick} className="group/card block h-full overflow-hidden rounded-card border border-line bg-surface shadow-[0_10px_24px_-16px_rgb(21_24_29/0.35)]">
        <div ref={shared.ref}><ProductImage product={product} className="aspect-square" /></div>
        <div className="space-y-1 p-3">
          <h3 className="line-clamp-2">{product.title}</h3>
          <Money amount={product.price} className="block font-bold" />
          <div className="text-[11px] text-muted">{fmt(t.product.codReturn, { n: product.returnDays })}</div>
        </div>
        </Link>
      </FloatCard>
    );
  }

  const flash = variant === "flash" && product.flash;
  return (
    <FloatCard seed={product.id} className="h-full" tilt={4}>
    <div className="relative h-full overflow-hidden rounded-card border border-line bg-surface shadow-[0_10px_24px_-16px_rgb(21_24_29/0.35)]">
      <Link href={href} onClick={shared.onClick} className="group/card block">
        <div ref={shared.ref} className="relative">
          <ProductImage product={product} className={flash ? "aspect-[4/3]" : "aspect-square"} />
          {off > 0 && (
            <span className="absolute left-2.5 top-2.5 rounded-full bg-brand px-2 py-0.5 text-[11px] font-bold text-white">-{off}%</span>
          )}
        </div>
        <div className="space-y-1.5 p-3">
          {seller && variant === "default" && (
            <div className="flex items-center gap-1.5 text-[12px] text-muted">
              <span className="size-2 rounded-full bg-brand" aria-hidden="true" />
              {seller.name}
              <span className="sr-only">verified seller</span>
            </div>
          )}
          <h3 className="line-clamp-2 min-h-[2.7em]">{product.title}</h3>
          {variant === "default" && (
            <div className="flex items-center gap-1 text-xs text-muted">
              <Star size={14} weight="fill" className="text-star" aria-hidden="true" />
              <span className="font-semibold text-ink">{product.rating}</span>
              <span>({product.reviewCount} {t.product.reviews})</span>
            </div>
          )}
          <Price product={product} big={variant === "default"} />
          {flash && product.flash && (
            <div>
              <div className="h-1.5 overflow-hidden rounded-full bg-black/8" role="progressbar" aria-label="Sold" aria-valuenow={Math.round((product.flash.sold / (product.flash.sold + product.flash.left)) * 100)} aria-valuemin={0} aria-valuemax={100}>
                <div className="h-full rounded-full bg-brand" style={{ width: `${(product.flash.sold / (product.flash.sold + product.flash.left)) * 100}%` }} />
              </div>
              <div className="mt-1 text-[11px] font-semibold text-warning">{fmt(t.product.onlyLeft, { n: product.flash.left })}</div>
            </div>
          )}
          {variant === "default" && (
            <>
              <div className="text-[11px] text-muted">
                <MoneyText template={t.product.delivery} money={{ dhaka: site.deliveryFee.dhaka, outside: site.deliveryFee.outside }} />
              </div>
              <div className="flex gap-1.5 pt-0.5">
                {product.cod && <span className="rounded-md bg-success-soft px-1.5 py-0.5 text-[10px] font-bold text-success">{t.product.cod}</span>}
                <span className="rounded-md bg-black/5 px-1.5 py-0.5 text-[10px] font-bold text-muted">{fmt(t.product.returnN, { n: product.returnDays })}</span>
              </div>
            </>
          )}
        </div>
      </Link>
      <WishlistButton product={product} />
    </div>
    </FloatCard>
  );
}
