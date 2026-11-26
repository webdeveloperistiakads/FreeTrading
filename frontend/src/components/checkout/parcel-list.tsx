"use client";

import { Money } from "@/components/ui/money";
import { ProductImage } from "@/components/ui/product-image";
import { QuantityStepper } from "@/components/ui/primitives";
import { Trash } from "@/components/ui/icons";
import { etaRange, maxQty, type Parcel } from "@/lib/pricing";
import { fmt, t } from "@/lib/messages";
import { lineKey, useCart } from "@/lib/stores";
import type { Seller } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

export function ParcelList({ parcels, sellers, district }: { parcels: Parcel[]; sellers: Seller[]; district: string }) {
  const { setQty, remove } = useCart();
  return (
    <div className="space-y-4">
      {parcels.map((parcel, i) => (
        <section key={parcel.sellerSlug} aria-label={`Parcel ${i + 1}`} className="overflow-hidden rounded-card border border-line">
          <header className="flex flex-wrap items-center justify-between gap-2 bg-page px-4 py-2.5 text-[0.8125rem]">
            <span className="font-semibold">Parcel {i + 1} · {sellers.find((s) => s.slug === parcel.sellerSlug)?.name}</span>
            <span className="text-muted">arrives {etaRange(district)}</span>
          </header>
          <ul className="divide-y divide-line bg-surface">
            {parcel.lines.map(({ item, product }) => (
              <li key={lineKey(item)} className="flex gap-3 p-4">
                <ProductImage product={product} className="size-16 shrink-0 rounded-lg" sizes="64px" />
                <div className="flex-1">
                  <div className="line-clamp-2 text-[0.9375rem] font-semibold">{product.title}</div>
                  <div className="text-xs text-muted">
                    {product.variants?.find((v) => v.id === item.variantId)?.label ?? "Standard"} · COD · {fmt(t.product.returnN, { n: product.returnDays })}
                  </div>
                  <div className="mt-2 flex items-center justify-between gap-2">
                    <QuantityStepper value={item.qty} onChange={(n) => void setQty(lineKey(item), n)} max={Math.max(1, item.line?.maxQty ?? maxQty(product))} />
                    <Money amount={product.price * item.qty} className="font-bold" />
                  </div>
                </div>
                <LiquidButton type="button" variant="icon" bare size="none" onClick={() => void remove(lineKey(item))} aria-label={`Remove ${product.title}`} className="size-9 self-start [--text:var(--muted)]"><Trash size="1.25rem" /></LiquidButton>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
