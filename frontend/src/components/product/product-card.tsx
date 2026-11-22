"use client";

import Link from "next/link";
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

interface Props {
  product: Product;
  seller?: Seller;
  variant?: "default" | "flash" | "mini";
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
    <button
      type="button"
      aria-pressed={on}
      aria-label={on ? "Remove from wishlist" : "Add to wishlist"}
      onClick={(e) => {
        e.preventDefault();
        toggle(product.id);
        push(on ? "Removed from wishlist" : "Saved to wishlist");
      }}
      className="absolute right-2.5 top-2.5 flex size-8 items-center justify-center rounded-full bg-surface/90 hover:bg-surface"
    >
      <Heart size={18} weight={on ? "fill" : "regular"} className={on ? "text-brand" : "text-ink"} />
    </button>
  );
}

export function ProductCard({ product, seller, variant = "default" }: Props) {
  const href = `/p/${product.slug}`;
  const off = discountPercent(product.price, product.oldPrice);

  if (variant === "mini") {
    return (
      <FloatCard seed={product.id} className="h-full" tilt={4}>
        <Link href={href} className="block h-full overflow-hidden rounded-card border border-line bg-surface shadow-[0_10px_24px_-16px_rgb(21_24_29/0.35)]">
        <ProductImage product={product} className="aspect-square" />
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
      <Link href={href} className="block">
        <div className="relative">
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
