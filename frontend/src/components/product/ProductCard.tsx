"use client";

import { isRated, reviewsLabel } from "@/lib/rating";
import { requireAuth } from "@/lib/auth/gate";
import { Link } from "@/lib/view-transitions";
import { useLayoutEffect, useRef, useState } from "react";
import { ArrowCounterClockwise, Check, Heart, Plus, SealCheck, ShoppingBagOpen, Star, Truck } from "@/components/ui/icons";
import { discountPercent } from "@/lib/format";
import { Money } from "@/components/ui/money";
import { fmt, t } from "@/lib/messages";
import { deliveryFees } from "@/lib/pricing";
import { Photo } from "@/components/ui/photo";
import { useWishlist } from "@/lib/stores";
import { useToast } from "@/components/ui/overlays";
import { addToCartWithFeedback } from "@/lib/cart-actions";
import type { Product, Seller } from "@/types";
import "./product-card.css";

interface Props {
  product: Product;
  seller?: Seller;
  /** "flash" adds the stock bar. Everything else is identical. */
  variant?: "default" | "flash";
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

const NEW_DAYS = 14;
function badgeFor(product: Product, off: number): { text: string; kind: "off" | "plain" } | null {
  if (off > 0) return { text: `-${off}%`, kind: "off" };
  const ageDays = (Date.now() - new Date(product.createdAt).getTime()) / 86400000;
  if (ageDays <= NEW_DAYS) return { text: "New", kind: "plain" };
  if (product.reviewCount >= 250) return { text: "Best seller", kind: "plain" };
  return null;
}

/** The one product card, used on every page that lists products. */
export function ProductCard({ product, seller, variant = "default" }: Props) {
  const href = `/p/${product.slug}`;
  const off = discountPercent(product.price, product.oldPrice);
  const shared = useSharedImage(product.slug);
  const on = useWishlist((s) => s.ids.includes(product.id));
  const toggle = useWishlist((s) => s.toggle);
  const push = useToast((s) => s.push);
  const [added, setAdded] = useState(false);

  const flash = variant === "flash" ? product.flash : undefined;
  const soldOut = product.flash?.left === 0;
  const badge = soldOut ? { text: "Sold out", kind: "plain" as const } : badgeFor(product, off);
  const second = product.images?.[1];

  const add = (e: React.MouseEvent<HTMLButtonElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (soldOut) return;
    addToCartWithFeedback(product, { source: shared.ref.current?.querySelector("img") ?? null });
    setAdded(true);
    window.setTimeout(() => setAdded(false), 1000);
  };

  return (
    <article className={`pc${soldOut ? " pc-soldout" : ""}`}>
      <div ref={shared.ref} className={`pc-media${second ? " pc-has-2" : ""}`}>
        <Photo src={product.images?.[0]} alt="" fallbackFor={product.categorySlug} sizes="(max-width: 760px) 50vw, (max-width: 1100px) 33vw, (max-width: 1600px) 20vw, 16vw" className="pc-img pc-img-1" />
        {second && <Photo src={second} alt="" fallbackFor={product.categorySlug} sizes="(max-width: 760px) 50vw, (max-width: 1100px) 33vw, (max-width: 1600px) 20vw, 16vw" className="pc-img pc-img-2" />}
        {badge && <span className={`pc-badge${badge.kind === "off" ? " pc-badge-off" : ""}`}>{badge.text}</span>}
        <button
          type="button"
          className="pc-wish"
          aria-pressed={on}
          aria-label={`${on ? "Remove" : "Add"} ${product.title} ${on ? "from" : "to"} wishlist`}
          onClick={(e) => {
            e.preventDefault();
            if (!requireAuth({ type: "wishlist", productId: product.id, preview: { title: product.title, image: product.images?.[0] } })) return;
            toggle(product.id);
            push(on ? "Removed from wishlist" : "Saved to wishlist");
          }}
        >
          <Heart key={String(on)} size="1.0625rem" weight={on ? "fill" : "regular"} aria-hidden="true" />
        </button>
        <button type="button" className="pc-quick" disabled={soldOut} aria-label={`Add ${product.title} to cart`} onClick={add}>
          {added ? <Check size="1.0625rem" weight="bold" aria-hidden="true" /> : <ShoppingBagOpen size="1.0625rem" aria-hidden="true" />}
          {added ? "Added" : "Add to cart"}
        </button>
        <button type="button" className="pc-plus" disabled={soldOut} aria-label={`Add ${product.title} to cart`} onClick={add}>
          {added ? <Check size="1.125rem" weight="bold" aria-hidden="true" /> : <Plus size="1.125rem" weight="bold" aria-hidden="true" />}
        </button>
      </div>

      <div className="pc-body">
        {seller && (
          <div className="pc-seller">
            <SealCheck size="0.8125rem" weight="fill" color="#f86b1b" aria-hidden="true" />
            <span>{seller.name}</span>
            <span className="sr-only">verified seller</span>
          </div>
        )}
        <h3 className="pc-title">
          <Link href={href} onClick={shared.onClick} className="pc-link">
            {product.title}
          </Link>
        </h3>
        <div className="pc-rating">
          {isRated(product) ? (
            <>
              <Star size="0.8125rem" weight="fill" color="#f5a524" aria-hidden="true" />
              <b>{product.rating}</b>
              <span>· {reviewsLabel(product.reviewCount)}</span>
            </>
          ) : (
            <span>No reviews yet</span>
          )}
        </div>
        <div className="pc-price">
          <Money amount={product.price} className="pc-price-now" />
          {product.oldPrice && product.oldPrice > product.price && <Money amount={product.oldPrice} className="pc-price-old" />}
        </div>
        {flash && (
          <div className="pc-stock">
            <div
              className="pc-stock-bar"
              role="progressbar"
              aria-label="Sold"
              aria-valuenow={Math.round((flash.sold / (flash.sold + flash.left)) * 100)}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <i style={{ width: `${(flash.sold / (flash.sold + flash.left)) * 100}%` }} />
            </div>
            <p>{fmt(t.product.onlyLeft, { n: flash.left })}</p>
          </div>
        )}
        <div className="pc-meta">
          <span>
            <Truck size="0.875rem" aria-hidden="true" />
            <Money amount={deliveryFees.dhaka} /> Dhaka
          </span>
          <span>
            <ArrowCounterClockwise size="0.875rem" aria-hidden="true" />
            {product.returnDays}-day return
          </span>
        </div>
      </div>
    </article>
  );
}
