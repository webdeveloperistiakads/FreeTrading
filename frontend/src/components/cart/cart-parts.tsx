"use client";

import { useEffect, useRef, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { FREE_DELIVERY_AT } from "@/config/site";
import { maxQty } from "@/lib/pricing";
import { lineKey, useCart, useWishlist } from "@/lib/stores";
import { addToCartWithFeedback } from "@/lib/cart-actions";
import { Money } from "@/components/ui/money";
import { ProductImage } from "@/components/ui/product-image";
import { QuantityStepper, StatusChip } from "@/components/ui/primitives";
import { LiquidButton } from "@/components/ui/LiquidButton";
import { useToast } from "@/components/ui/overlays";
import { Check, Heart, Trash, Truck, WarningCircle } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import type { CartLine } from "@/lib/pricing";
import type { Product } from "@/types";

/* ------------------------------ one cart row ------------------------------ */
export function CartRow({ line, selected }: { line: CartLine; selected: boolean }) {
  const { item, product } = line;
  const { setQty, remove, insertAt, saveForLater, toggleSelect } = useCart();
  const wish = useWishlist();
  const pushRich = useToast((s) => s.pushRich);
  const push = useToast((s) => s.push);
  const [leaving, setLeaving] = useState(false);
  const key = lineKey(item);
  const limit = Math.max(1, item.line?.maxQty ?? maxQty(product));
  const variant = product.variants?.find((v) => v.id === item.variantId);
  const left = product.flash?.left;

  const collapse = (after: () => void) => {
    setLeaving(true);
    window.setTimeout(after, window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 300);
  };
  const onRemove = () =>
    collapse(() => {
      const index = useCart.getState().items.findIndex((i) => lineKey(i) === key);
      void remove(key);
      pushRich({
        title: "Removed from cart",
        body: product.title,
        image: product.images?.[0],
        duration: 5000,
        actions: [{ label: "Undo", primary: true, onClick: () => insertAt(item, index) }],
      });
    });
  const onSave = () =>
    collapse(() => {
      void saveForLater(key);
      if (!wish.ids.includes(product.id)) wish.toggle(product.id);
      push("Saved for later and added to your wishlist");
    });

  return (
    <li
      data-cart-row={product.slug}
      className="grid transition-[grid-template-rows,opacity] duration-300 ease-out"
      style={{ gridTemplateRows: leaving ? "0fr" : "1fr", opacity: leaving ? 0 : 1 }}
    >
      <div className="min-h-0 overflow-hidden">
        <div className={cn("flex gap-3 p-4 sm:gap-4", !selected && "opacity-60")}>
          <input
            type="checkbox"
            checked={selected}
            onChange={() => toggleSelect(key)}
            aria-label={`Select ${product.title}`}
            className="mt-1 size-5 shrink-0 accent-[var(--brand)]"
          />
          <Link href={`/p/${product.slug}`} className="shrink-0" aria-label={product.title}>
            <ProductImage product={product} className="size-[5.5rem] rounded-xl" sizes="88px" />
          </Link>
          <div className="min-w-0 flex-1 space-y-2">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <Link href={`/p/${product.slug}`} className="line-clamp-2 text-[0.9375rem] font-semibold hover:underline">{product.title}</Link>
                <div className="text-xs text-muted">{variant?.label ?? "Standard"}</div>
              </div>
              <Money amount={product.price * item.qty} className="shrink-0 text-base font-bold" />
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {product.cod && <StatusChip>COD</StatusChip>}
              <StatusChip>{product.returnDays}-day return</StatusChip>
              <span className="flex items-baseline gap-1.5 text-sm">
                <Money amount={product.price} className="font-semibold" />
                {product.oldPrice && <Money amount={product.oldPrice} className="text-xs text-muted line-through" />}
              </span>
            </div>
            {item.line?.warnings.map((w) => (
              <p key={w.code} className="flex items-start gap-1 text-xs font-semibold text-danger"><WarningCircle size="0.875rem" weight="bold" aria-hidden="true" />{w.message}</p>
            ))}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-3">
                <QuantityStepper value={item.qty} onChange={(n) => void setQty(key, Math.min(n, limit))} max={limit} />
                {left !== undefined && left <= 5 && (
                  <span className="flex items-center gap-1 text-xs font-semibold text-danger"><WarningCircle size="0.875rem" weight="bold" aria-hidden="true" />Only {left} left</span>
                )}
                {item.qty >= limit && product.flash && (left === undefined || left > 5) && (
                  <span className="text-xs text-muted">Limit {limit} per order</span>
                )}
              </div>
              <div className="flex items-center gap-1">
                <LiquidButton type="button" variant="soft" bare size="none" onClick={onSave} className="h-8 gap-1.5 px-2.5 text-[0.8125rem]">
                  <Heart size="1rem" aria-hidden="true" /> Save for later
                </LiquidButton>
                <LiquidButton type="button" variant="soft" bare size="none" onClick={onRemove} aria-label={`Remove ${product.title}`} className="h-8 gap-1.5 px-2.5 text-[0.8125rem] [--text:var(--danger)]">
                  <Trash size="1rem" aria-hidden="true" /> Remove
                </LiquidButton>
              </div>
            </div>
          </div>
        </div>
      </div>
    </li>
  );
}

/* ------------------------- free-delivery progress bar ------------------------- */
const STAR = "M12 0 C12.6 7 17 11.4 24 12 C17 12.6 12.6 17 12 24 C11.4 17 7 12.6 0 12 C7 11.4 11.4 7 12 0Z";

export function FreeDeliveryBar({ amount }: { amount: number }) {
  const target = FREE_DELIVERY_AT ?? 0;
  const progress = target ? Math.min(1, amount / target) : 0;
  const unlocked = target > 0 && amount >= target;
  const [shown, setShown] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const was = useRef<boolean | null>(null);

  // The bar fills from empty on arrival, then follows the amount.
  useEffect(() => {
    const id = requestAnimationFrame(() => requestAnimationFrame(() => setShown(progress)));
    return () => cancelAnimationFrame(id);
  }, [progress]);

  // A short sparkle when the target is crossed (not when the page opens already unlocked).
  useEffect(() => {
    if (was.current === false && unlocked && box.current && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const host = box.current;
      for (let i = 0; i < 9; i++) {
        const el = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        el.setAttribute("viewBox", "0 0 24 24");
        el.innerHTML = `<path d="${STAR}" fill="#F86B1B"/>`;
        const size = 8 + Math.random() * 8;
        Object.assign(el.style, { position: "absolute", right: "6%", top: "4px", width: `${size}px`, height: `${size}px`, pointerEvents: "none" });
        host.appendChild(el);
        const ang = (Math.PI * 2 * i) / 9 + Math.random() * 0.5;
        const dist = 24 + Math.random() * 34;
        el.animate(
          [
            { transform: "translate(0,0) scale(0) rotate(0deg)", opacity: 1 },
            { transform: `translate(${Math.cos(ang) * dist}px, ${Math.sin(ang) * dist - 10}px) scale(1) rotate(90deg)`, opacity: 1, offset: 0.5 },
            { transform: `translate(${Math.cos(ang) * dist * 1.3}px, ${Math.sin(ang) * dist * 1.3 - 10}px) scale(0) rotate(180deg)`, opacity: 0 },
          ],
          { duration: 800, easing: "cubic-bezier(0.2,0.7,0.3,1)" },
        ).onfinish = () => el.remove();
      }
    }
    was.current = unlocked;
  }, [unlocked]);

  if (FREE_DELIVERY_AT === null) return null;

  return (
    <div ref={box} data-free-delivery className="relative">
      <p className="text-sm font-semibold">
        {unlocked ? (
          <span className="flex items-center gap-1.5 text-success"><Check size="1rem" weight="bold" aria-hidden="true" />You&apos;ve unlocked free delivery!</span>
        ) : (
          <>Add <Money amount={target - amount} className="text-brand" /> more for free delivery</>
        )}
      </p>
      <div className="relative mt-5 h-2 rounded-full bg-black/10">
        <div
          data-free-delivery-fill
          className="h-full rounded-full bg-brand transition-[width] duration-[900ms] ease-[cubic-bezier(0.22,1,0.36,1)]"
          style={{ width: `${shown * 100}%` }}
        />
        <span
          className="absolute -top-[1.375rem] flex size-[1.375rem] items-center justify-center text-brand transition-[left] duration-[900ms] ease-[cubic-bezier(0.22,1,0.36,1)]"
          style={{ left: `calc(${shown * 100}% - ${shown * 22}px)` }}
          aria-hidden="true"
        >
          <Truck size="1.375rem" weight="fill" className={cn(shown > 0 && shown < 1 && "truck-ride")} />
        </span>
      </div>
    </div>
  );
}

/* ------------------------------- saved for later ------------------------------- */
export function SavedRow({ product, onMove, onRemove }: { product: Product; onMove: () => void; onRemove: () => void }) {
  return (
    <li className="flex items-center gap-3 p-4">
      <Link href={`/p/${product.slug}`} className="shrink-0" aria-label={product.title}>
        <ProductImage product={product} className="size-16 rounded-lg" sizes="64px" />
      </Link>
      <div className="min-w-0 flex-1">
        <Link href={`/p/${product.slug}`} className="line-clamp-1 text-sm font-semibold hover:underline">{product.title}</Link>
        <Money amount={product.price} className="text-sm font-bold" />
      </div>
      <LiquidButton type="button" variant="soft" size="none" onClick={onMove} className="h-9 px-3 text-[0.8125rem]">Move to cart</LiquidButton>
      <LiquidButton type="button" variant="icon" bare size="none" aria-label={`Remove ${product.title}`} onClick={onRemove} className="size-9 [--text:var(--muted)]"><Trash size="1.125rem" /></LiquidButton>
    </li>
  );
}

/* ------------------------------- you may also like ------------------------------- */
export function RecCard({ product }: { product: Product }) {
  const photo = useRef<HTMLAnchorElement>(null);
  return (
    <li className="w-[12.5rem] shrink-0 snap-start overflow-hidden rounded-card border border-line bg-surface">
      <Link ref={photo} href={`/p/${product.slug}`} className="block" data-rec-photo>
        <ProductImage product={product} className="aspect-square w-full" sizes="200px" />
      </Link>
      <div className="space-y-2 p-3">
        <Link href={`/p/${product.slug}`} className="line-clamp-2 min-h-[2.5rem] text-[0.8125rem] font-semibold hover:underline">{product.title}</Link>
        <div className="flex items-baseline gap-1.5">
          <Money amount={product.price} className="font-bold" />
          {product.oldPrice && <Money amount={product.oldPrice} className="text-xs text-muted line-through" />}
        </div>
        <LiquidButton type="button" variant="primary" size="none" className="h-9 w-full text-[0.8125rem]" onClick={() => addToCartWithFeedback(product, { source: photo.current })}>
          Add to cart
        </LiquidButton>
      </div>
    </li>
  );
}
