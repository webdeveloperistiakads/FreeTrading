"use client";

import { requireAuth } from "@/lib/auth/gate";
import { useState } from "react";
import { Link } from "@/lib/view-transitions";
import { FileText, Heart, ShoppingCart } from "@/components/ui/icons";
import { CapsuleSpinner } from "@/components/loading/CapsuleSpinner";
import { Photo } from "@/components/ui/photo";
import { MedicineRender } from "@/components/pharmacy/MedicinePack";
import { Taka } from "@/components/ui/money";
import { groupSouthAsian } from "@/lib/format";
import { addToCartWithFeedback } from "@/lib/cart-actions";
import { useWishlist } from "@/lib/stores";
import { useToast } from "@/components/ui/overlays";
import { useMedicineProducts } from "@/lib/use-medicine-products";
import type { Medicine } from "@/mock/medicines";
import "./pharmacy.css";

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** One medicine: generic name, brand, pack, price with a Strip / Box switch (or a stock tag), and Add to cart. Rx items still add to the cart and need a prescription at checkout. */
export function MedicineCard({ medicine: m }: { medicine: Medicine }) {
  const [box, setBox] = useState(false);
  const [busy, setBusy] = useState(false);
  const products = useMedicineProducts();
  const strip = products?.get(m.slug);
  const stripId = strip?.id ?? "";
  const wished = useWishlist((s) => s.ids.includes(stripId));
  const toggleWish = useWishlist((s) => s.toggle);
  const push = useToast((s) => s.push);

  const hasBox = m.stripsPerBox > 1 && m.stock === "in";
  const n = box && hasBox ? m.stripsPerBox : 1;
  // What is bought is the shop's real product; the built-in price shows until it has loaded.
  const product = box && hasBox ? products?.get(`${m.slug}-box`) : strip;
  const price = product?.price ?? m.price * n;
  const mrp = product ? product.oldPrice : m.mrp ? m.mrp * n : undefined;
  const off = mrp && mrp > price ? Math.round(((mrp - price) / mrp) * 100) : 0;
  const unit = box && hasBox ? "box" : m.unit;
  const parts = m.strength ? m.strength : "";

  const add = async (e: React.MouseEvent<HTMLButtonElement>) => {
    e.preventDefault();
    if (busy) return;
    const source = e.currentTarget.closest(".mc")?.querySelector("img, svg") ?? null; // read before the await: the event is gone after it
    setBusy(true);
    if (product) await addToCartWithFeedback(product, { source });
    else push("This medicine cannot be added right now. Please try again in a moment.", "error");
    setBusy(false);
  };

  return (
    <article className="mc">
      <div className="mc-img">
        {m.imageSrc ? (
          <Photo src={m.imageSrc} alt="" fit="contain" fallbackFor="medicine" sizes="(min-width: 1100px) 22vw, 50vw" className="mc-photo" />
        ) : (
          <div className="mc-photo mc-render" aria-hidden="true"><MedicineRender medicine={m} /></div>
        )}
        <div className="mc-badges">
          {m.rx && <span className="mc-badge mc-rx">Rx</span>}
          {off > 0 && <span className="mc-badge mc-off">-{off}%</span>}
        </div>
        <button type="button" className="mc-heart" aria-pressed={wished} aria-label={`${wished ? "Remove" : "Add"} ${m.brand} ${wished ? "from" : "to"} wishlist`} onClick={() => { if (!stripId || !requireAuth({ type: "wishlist", productId: stripId })) return; toggleWish(stripId); push(wished ? "Removed from wishlist" : "Saved to wishlist"); }}>
          <Heart size="1.0625rem" weight={wished ? "fill" : "regular"} aria-hidden="true" />
        </button>
      </div>
      <div className="mc-body">
        <div className="mc-generic">{m.generic} {parts}</div>
        <h3 className="mc-brand">
          <Link href={`/p/${m.slug}`}>{m.brand} <span>{m.strength}</span></Link>
        </h3>
        <div className="mc-form">{m.form} · {m.packLabel}</div>
        <div className="mc-maker">{m.manufacturer}</div>
        <div className="mc-buy">
          <div>
            <div className="mc-price"><Taka />{groupSouthAsian(price)} <small>/ {unit}</small></div>
            {mrp && mrp > price && <div className="mc-mrp"><Taka />{groupSouthAsian(mrp)}</div>}
          </div>
          {hasBox ? (
            <div className="mc-seg" role="group" aria-label="Pack size">
              <button type="button" aria-pressed={!box} onClick={() => setBox(false)}>{cap(m.unit)}</button>
              <button type="button" aria-pressed={box} onClick={() => setBox(true)}>Box</button>
            </div>
          ) : (
            <span className={`mc-stock${m.stock === "low" ? " mc-stock-low" : ""}`}>{m.stock === "low" ? "Low stock" : "In stock"}</span>
          )}
        </div>
        <button type="button" className="mc-add" data-busy={busy || undefined} disabled={busy} aria-busy={busy} onClick={add} aria-label={`${m.rx ? "Add, prescription needed: " : "Add to cart: "}${m.brand} ${m.strength}`}>
          {busy ? <><CapsuleSpinner size="1.25rem" tone="onBrand" />Adding…</> : m.rx ? <><FileText size="1.125rem" aria-hidden="true" />Add · Rx needed</> : <><ShoppingCart size="1.125rem" aria-hidden="true" />Add to cart</>}
        </button>
      </div>
    </article>
  );
}
