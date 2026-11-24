"use client";

import { TextInput } from "@/components/forms";
import { Hash } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import { getMyOrders, getProductsByIds } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { placeholders } from "@/config/site";
import { Money } from "@/components/ui/money";
import { Button, ButtonLink } from "@/components/ui/button";
import { Modal, useToast } from "@/components/ui/overlays";
import { EmptyState, OrderTimeline, SegmentedControl, Skeleton, StatusChip } from "@/components/ui/primitives";
import { Phone } from "@/components/ui/icons";
import { OrderActions } from "@/components/account/order-actions";
import { ProductImage } from "@/components/ui/product-image";
import { statusLabel, statusTone } from "@/components/order/order-card";
import { cn } from "@/lib/utils";
import type { Order, Product } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

const tabs = ["All", "To receive", "Delivered", "Returns"] as const;
type Tab = (typeof tabs)[number];
const inTab = (o: Order, t: Tab) =>
  t === "All" || (t === "To receive" && ["confirmed", "packed", "out-for-delivery"].includes(o.status)) || (t === "Delivered" && o.status === "delivered") || (t === "Returns" && o.status === "return-in-progress");

const headline: Record<Order["status"], string> = {
  confirmed: "Confirmed, packing soon",
  packed: "Packed, waiting for the courier",
  "out-for-delivery": "Arriving today",
  delivered: "Delivered",
  "return-in-progress": "Return in progress",
};

export function OrdersView() {
  const push = useToast((s) => s.push);
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [activeId, setActiveId] = useState<string>();
  const [tab, setTab] = useState<Tab>("All");
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelled, setCancelled] = useState<string[]>([]);
  const [lookup, setLookup] = useState("");

  useEffect(() => {
    void getMyOrders().then(async (o) => {
      setOrders(o);
      setActiveId(o[0]?.id);
      setProducts(await getProductsByIds([...new Set(o.flatMap((x) => (x.items ?? []).map((i) => i.productId)))]));
    });
  }, []);

  const shown = useMemo(() => (orders ?? []).filter((o) => inTab(o, tab)), [orders, tab]);
  const active = orders?.find((o) => o.id === activeId);
  const thumb = (o: Order) => products.find((p) => p.id === o.items?.[0]?.productId);
  const canCancel = (o: Order) => !cancelled.includes(o.id) && ["confirmed", "packed"].includes(o.status);
  const riderPhone = placeholders.riderPhone;

  if (!orders) return <div className="space-y-4"><Skeleton className="h-10 w-64" /><Skeleton className="h-64" /><Skeleton className="h-48" /></div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[1.875rem] md:text-[2.25rem]">My orders</h1>
          <p className="text-muted">Pick an order to see where it is.</p>
        </div>
        <form action="/track" className="flex gap-2">
          <div className="w-52"><TextInput name="id" icon={Hash} value={lookup} onChange={(e) => setLookup(e.target.value)} placeholder="Order ID" aria-label="Order ID" /></div>
          <Button type="submit" variant="dark">Track</Button>
        </form>
      </div>

      {active && (
        <motion.section key={active.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.2 }} aria-label={`Order ${active.id}`} className="overflow-hidden rounded-card border border-line bg-surface">
          <header className="flex flex-wrap items-center justify-between gap-3 bg-slate p-5 text-white">
            <div>
              <div className="font-bold">{active.id} · {active.title.length > 40 ? `${active.title.slice(0, 40)}…` : active.title}</div>
              <div className="text-lg font-bold">{cancelled.includes(active.id) ? "Cancelled" : headline[active.status]}</div>
              {active.courier && <div className="text-sm text-white/75">Courier: {active.courier}</div>}
            </div>
            <span className="rounded-full bg-brand px-3 py-1.5 text-sm font-bold">Pay on delivery <Money amount={active.codAmount} /></span>
          </header>
          <div className="space-y-5 p-5">
            <div className="overflow-x-auto"><div className="min-w-[35rem]"><OrderTimeline events={active.events} orientation="horizontal" /></div></div>
            <div className="flex flex-wrap gap-3">
              {riderPhone.startsWith("[") ? (
                <Button variant="outline" onClick={() => push("The rider's number will be shown here once it is available.", "error")}><Phone size="1.25rem" aria-hidden="true" /> Call the rider</Button>
              ) : (
                <ButtonLink href={`tel:${riderPhone}`} variant="outline"><Phone size="1.25rem" aria-hidden="true" /> Call the rider</ButtonLink>
              )}
              <Button variant="outline" disabled={!canCancel(active)} onClick={() => setCancelOpen(true)} title={canCancel(active) ? undefined : "This order is already with the courier"}>Cancel order</Button>
              <ButtonLink href={`/track?id=${active.id}`} variant="ghost">Track page</ButtonLink>
            </div>
            {!canCancel(active) && !cancelled.includes(active.id) && <p className="text-xs text-muted">Orders cannot be cancelled once they are with the courier.</p>}
          </div>
        </motion.section>
      )}

      <section aria-labelledby="all-orders" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="all-orders" className="text-[1.375rem]">All orders</h2>
          <SegmentedControl label="Filter orders" options={tabs} value={tab} onChange={setTab} />
        </div>
        {shown.length === 0 ? <EmptyState title="No orders here" body="Orders in this group will show up here." /> : (
          <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
            {shown.map((o) => {
              const p = thumb(o);
              return (
                <li key={o.id} className={cn("flex items-center gap-2 pr-3", o.id === activeId && "bg-brand-soft")}>
                  <LiquidButton type="button" variant="soft" size="none" onClick={() => { setActiveId(o.id); window.scrollTo({ top: 0, behavior: "smooth" }); }} aria-current={o.id === activeId} className="min-w-0 flex-1 justify-start gap-4 rounded-none border-0 p-4 text-left font-normal">
                    {p ? <ProductImage product={p} className="size-14 shrink-0 rounded-lg" sizes="56px" /> : <span className="size-14 shrink-0 rounded-lg bg-page" />}
                    <span className="min-w-0 flex-1">
                      <span className="line-clamp-1 text-[0.9375rem] font-semibold">{o.title}</span>
                      <span className="text-[0.8125rem] text-muted">{o.id} · {formatDate(o.placedAt)}</span>
                    </span>
                    <StatusChip tone={cancelled.includes(o.id) ? "neutral" : statusTone[o.status]}>{cancelled.includes(o.id) ? "Cancelled" : statusLabel[o.status]}</StatusChip>
                    <Money amount={o.codAmount} className="hidden w-20 text-right font-bold sm:block" />
                  </LiquidButton>
                  <OrderActions order={o} canCancel={canCancel(o) && !cancelled.includes(o.id)} onCancel={() => { setActiveId(o.id); setCancelOpen(true); }} />
                </li>
              );
            })}
          </ul>
        )}
        <p className="text-xs text-muted">This is a preview with a sample account. Real sign-in comes in Phase 2. <Link href="/coming-soon" className="underline">Sign in</Link></p>
      </section>

      <Modal open={cancelOpen} onOpenChange={setCancelOpen} title="Cancel this order?">
        <p className="text-sm text-muted">{active?.id} will be cancelled. You have not paid anything, so there is nothing to refund.</p>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="outline" onClick={() => setCancelOpen(false)}>Keep order</Button>
          <Button variant="dark" onClick={() => { if (active) setCancelled((c) => [...c, active.id]); setCancelOpen(false); push("Order cancelled"); }}>Cancel order</Button>
        </div>
      </Modal>
    </div>
  );
}
