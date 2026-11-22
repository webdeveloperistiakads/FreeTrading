"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Money } from "@/components/ui/money";
import { ButtonLink } from "@/components/ui/button";
import { CheckCircle } from "@/components/ui/icons";
import { Skeleton } from "@/components/ui/primitives";
import type { Order } from "@/types";

export function OrderSuccess() {
  const ids = (useSearchParams().get("o") ?? "").split(",").filter(Boolean);
  const [orders, setOrders] = useState<Order[] | null>(null);

  useEffect(() => {
    let raw: Order[] = [];
    try {
      raw = JSON.parse(localStorage.getItem("ft-orders") ?? "[]") as Order[];
    } catch {}
    setOrders(raw.filter((o) => ids.includes(o.id)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ids.join(",")]);

  if (orders === null) return <Skeleton className="mx-auto h-72 max-w-xl" />;
  const total = orders.reduce((s, o) => s + o.codAmount, 0);

  return (
    <div className="mx-auto max-w-xl space-y-6 rounded-hero border border-line bg-surface p-8 text-center">
      <span className="mx-auto flex size-16 items-center justify-center rounded-full bg-success-soft text-success"><CheckCircle size={40} weight="fill" aria-hidden="true" /></span>
      <div>
        <h1 className="text-[30px] md:text-[34px]">Order placed</h1>
        <p className="mt-2 text-muted">We will confirm by SMS code or a phone call before shipping.</p>
      </div>
      {orders.length > 0 ? (
        <ul className="space-y-2 text-left">
          {orders.map((o, i) => (
            <li key={o.id} className="flex items-center justify-between gap-3 rounded-card bg-page px-4 py-3 text-sm">
              <span><span className="block text-xs text-muted">Parcel {i + 1}</span><b>{o.id}</b></span>
              <Money amount={o.codAmount} className="font-bold" />
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">We could not find these order IDs on this device: {ids.join(", ") || "none"}.</p>
      )}
      {orders.length > 0 && (
        <div className="rounded-card bg-brand-soft px-4 py-3">
          <div className="eyebrow text-muted">Pay on delivery</div>
          <Money amount={total} className="text-3xl font-extrabold text-brand" />
        </div>
      )}
      <div className="flex flex-col justify-center gap-3 sm:flex-row">
        <ButtonLink href="/track">Track order</ButtonLink>
        <ButtonLink href="/" variant="outline">Continue shopping</ButtonLink>
      </div>
    </div>
  );
}
