"use client";

import { useEffect, useState } from "react";
import { getSellers } from "@/lib/api";
import { splitParcels, totals } from "@/lib/pricing";
import { useCartLines } from "@/lib/use-cart-lines";
import { useLocation } from "@/lib/stores";
import { Money } from "@/components/ui/money";
import { ButtonLink } from "@/components/ui/button";
import { Breadcrumb } from "@/components/ui/overlays";
import { EmptyState, Skeleton } from "@/components/ui/primitives";
import { ParcelList } from "@/components/checkout/parcel-list";
import type { Seller } from "@/types";

export default function CartPage() {
  const { lines, ready } = useCartLines();
  const district = useLocation((s) => s.district);
  const [sellers, setSellers] = useState<Seller[]>([]);
  useEffect(() => {
    void getSellers().then(setSellers);
  }, []);
  const parcels = splitParcels(lines, district);
  const sum = totals(parcels);

  return (
    <div className="container-page space-y-6 py-6">
      <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Cart" }]} />
      <h1 className="text-[34px] md:text-[40px]">Your cart</h1>
      {!ready ? <Skeleton className="h-64" /> : lines.length === 0 ? (
        <EmptyState title="Your cart is empty" body="Add something you like. You pay the rider in cash when it arrives." action={<ButtonLink href="/">Start shopping</ButtonLink>} />
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[1fr_360px]">
          <ParcelList parcels={parcels} sellers={sellers} district={district} />
          <aside className="space-y-3 rounded-card border border-line bg-surface p-5 lg:sticky lg:top-4">
            <h2 className="text-[20px]">Summary</h2>
            <div className="flex justify-between text-sm"><span className="text-muted">Items</span><Money amount={sum.items} /></div>
            <div className="flex justify-between text-sm"><span className="text-muted">Delivery · {sum.parcels} parcel{sum.parcels > 1 ? "s" : ""}</span><Money amount={sum.delivery} /></div>
            <div className="border-t border-line pt-3"><div className="eyebrow text-muted">Pay on delivery</div><Money amount={sum.total} className="text-3xl font-extrabold" /></div>
            <ButtonLink href="/checkout" size="lg" className="w-full">Go to checkout</ButtonLink>
          </aside>
        </div>
      )}
    </div>
  );
}
