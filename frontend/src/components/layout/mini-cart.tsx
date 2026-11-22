"use client";

import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { getProductsByIds } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { useCart } from "@/lib/stores";
import { Drawer } from "@/components/ui/overlays";
import { ProductImage } from "@/components/ui/product-image";
import { QuantityStepper } from "@/components/ui/primitives";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/primitives";
import type { Product } from "@/types";

export function MiniCart() {
  const { items, open, setOpen, setQty, remove } = useCart();
  const [products, setProducts] = useState<Product[]>([]);

  useEffect(() => {
    let live = true;
    getProductsByIds(items.map((i) => i.productId)).then((p) => live && setProducts(p));
    return () => {
      live = false;
    };
  }, [items]);

  const rows = items.map((i) => ({ item: i, product: products.find((p) => p.id === i.productId) })).filter((r) => r.product);
  const subtotal = rows.reduce((s, r) => s + (r.product?.price ?? 0) * r.item.qty, 0);

  return (
    <Drawer open={open} onOpenChange={setOpen} title={`Your cart (${items.length})`}>
      {rows.length === 0 ? (
        <div className="p-5">
          <EmptyState title="Your cart is empty" body="Add something and pay the rider in cash when it arrives." action={<ButtonLink href="/" onClick={() => setOpen(false)}>Start shopping</ButtonLink>} />
        </div>
      ) : (
        <div className="flex h-full flex-col">
          <ul className="flex-1 divide-y divide-line overflow-y-auto px-5">
            {rows.map(({ item, product }) =>
              product ? (
                <li key={item.productId} className="flex gap-3 py-4">
                  <ProductImage product={product} className="size-16 shrink-0 rounded-lg" iconSize={24} />
                  <div className="flex-1 space-y-2">
                    <div className="line-clamp-2 text-sm font-semibold">{product.title}</div>
                    <div className="flex items-center justify-between">
                      <QuantityStepper value={item.qty} onChange={(n) => setQty(item.productId, n)} max={product.flash?.maxPerOrder ?? 99} />
                      <span className="font-bold">{formatMoney(product.price * item.qty)}</span>
                    </div>
                  </div>
                  <button type="button" aria-label={`Remove ${product.title}`} onClick={() => remove(item.productId)} className="self-start rounded-lg p-1.5 text-muted hover:bg-black/5">
                    <Trash2 size={16} />
                  </button>
                </li>
              ) : null,
            )}
          </ul>
          <div className="space-y-3 border-t border-line p-5">
            <div className="flex justify-between text-sm"><span className="text-muted">Items subtotal</span><span className="font-bold">{formatMoney(subtotal)}</span></div>
            <p className="text-xs text-muted">Delivery is calculated at checkout. Pay the rider in cash.</p>
            <ButtonLink href="/checkout" onClick={() => setOpen(false)} className="w-full" size="lg">Go to checkout</ButtonLink>
          </div>
        </div>
      )}
    </Drawer>
  );
}
