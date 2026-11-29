"use client";

import { TextInput } from "@/components/forms";
import { Hash } from "@phosphor-icons/react";
import { motion } from "framer-motion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { isOnline, isPaid, cancelOrder, downloadServerInvoice, fetchOrder, listOrders, timelineEvents, uiStatus, type OrderDetail, type SellerOrder } from "@/lib/api/orders";
import { paymentPage } from "@/lib/api/payments";
import { formatDate } from "@/lib/format";
import { Money } from "@/components/ui/money";
import { Button, ButtonLink } from "@/components/ui/button";
import { Modal, useToast } from "@/components/ui/overlays";
import { EmptyState, OrderTimeline, SegmentedControl, Skeleton, StatusChip } from "@/components/ui/primitives";
import { DownloadSimple } from "@/components/ui/icons";
import { OrderActions } from "@/components/account/order-actions";
import { Photo } from "@/components/ui/photo";
import { statusLabel, statusTone } from "@/components/order/order-card";
import { toPath } from "@/lib/api/catalog";
import { cn } from "@/lib/utils";
import type { Order } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

const tabs = ["All", "To receive", "Delivered", "Cancelled"] as const;
type Tab = (typeof tabs)[number];
const inTab = (o: Order, t: Tab) =>
  t === "All" ||
  (t === "To receive" && !["delivered", "cancelled", "returned"].includes(o.status)) ||
  (t === "Delivered" && o.status === "delivered") ||
  (t === "Cancelled" && o.status === "cancelled");

/** Which parcel (or the whole order) the cancel dialog is about. */
type Cancelling = { number: string; parcel?: SellerOrder } | null;

function Parcel({ parcel, onCancel }: { parcel: SellerOrder; onCancel: () => void }) {
  return (
    <section aria-label={`Parcel ${parcel.number}`} data-parcel={parcel.number} className="space-y-4 rounded-card border border-line p-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="font-bold">{parcel.seller_name}</div>
          <div className="text-xs text-muted">{parcel.number}{parcel.courier_name && <> · {parcel.courier_name} {parcel.tracking_code}</>}</div>
        </div>
        <StatusChip tone={statusTone[uiStatus(parcel.status)]}>{parcel.status_label}</StatusChip>
      </header>
      <ul className="space-y-2">
        {parcel.items.map((i) => (
          <li key={i.variant_id} className="flex items-center gap-3 text-sm">
            <Photo src={toPath(i.image_url)} alt="" sizes="48px" className="size-12 shrink-0 rounded-lg" />
            <Link href={`/p/${i.product_slug}`} className="min-w-0 flex-1 hover:underline"><span className="line-clamp-1 font-semibold">{i.product_name}</span><span className="text-xs text-muted">{i.variant_name} · Qty {i.qty}</span></Link>
            <Money amount={i.line_total_poisha / 100} className="font-bold" />
          </li>
        ))}
      </ul>
      <div className="overflow-x-auto"><div className="min-w-[35rem]"><OrderTimeline events={timelineEvents(parcel.timeline)} orientation="horizontal" /></div></div>
      {parcel.can_cancel && <Button variant="outline" size="sm" onClick={onCancel}>Cancel this parcel</Button>}
    </section>
  );
}

export function OrdersView() {
  const push = useToast((s) => s.push);
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string>();
  const [detail, setDetail] = useState<OrderDetail | null>(null);
  const [tab, setTab] = useState<Tab>("All");
  const [cancelling, setCancelling] = useState<Cancelling>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [lookup, setLookup] = useState("");

  const load = useCallback(async () => {
    try {
      const list = await listOrders();
      setOrders(list);
      setFailed(null);
      setActiveId((id) => id ?? list[0]?.id);
    } catch (error) {
      setFailed((error as Error).message);
    }
  }, []);
  useEffect(() => void load(), [load]);

  useEffect(() => {
    if (!activeId) return;
    let live = true;
    fetchOrder(activeId).then(
      (d) => live && setDetail(d),
      (e: Error) => live && push(e.message, "error"),
    );
    return () => {
      live = false;
    };
  }, [activeId, push]);

  const shown = useMemo(() => (orders ?? []).filter((o) => inTab(o, tab)), [orders, tab]);
  const active = detail && detail.number === activeId ? detail : null;
  const canCancel = (o: Order) => (o.id === active?.number ? active.can_cancel : ["pending", "confirmed", "packed"].includes(o.status));

  const confirmCancel = async () => {
    if (!cancelling) return;
    setBusy(true);
    try {
      const fresh = await cancelOrder(cancelling.number, reason.trim() || "Cancelled by the customer", cancelling.parcel?.number);
      setDetail(fresh);
      push(cancelling.parcel ? "Parcel cancelled" : "Order cancelled");
      setCancelling(null);
      setReason("");
      await load();
    } catch (error) {
      push((error as Error).message, "error");
    }
    setBusy(false);
  };
  const download = async (number: string) => {
    try {
      await downloadServerInvoice(number);
    } catch (error) {
      push((error as Error).message, "error");
    }
  };

  if (failed && !orders) return <EmptyState title="We could not load your orders" body={failed} action={<Button onClick={() => void load()}>Try again</Button>} />;
  if (!orders) return <div className="space-y-4"><Skeleton className="h-10 w-64" /><Skeleton className="h-64" /><Skeleton className="h-48" /></div>;
  if (orders.length === 0) return <EmptyState title="No orders yet" body="Your orders appear here after you place one." action={<ButtonLink href="/">Start shopping</ButtonLink>} />;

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

      {activeId && !active && <Skeleton className="h-64" />}
      {active && (
        <motion.section key={active.number} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.2 }} aria-label={`Order ${active.number}`} className="overflow-hidden rounded-card border border-line bg-surface">
          <header className="flex flex-wrap items-center justify-between gap-3 bg-slate p-5 text-white">
            <div>
              <div className="font-bold">{active.number} · {active.seller_orders.length} seller order{active.seller_orders.length > 1 ? "s" : ""}</div>
              <div className="text-lg font-bold">{active.status_label}</div>
              <div className="text-sm text-white/75">{active.address.area}, {active.address.district}</div>
            </div>
            <span className="rounded-full bg-brand px-3 py-1.5 text-sm font-bold">{isPaid(active) ? (isOnline(active) ? "Paid online" : "Paid") : active.awaiting_payment ? "Waiting for payment" : isOnline(active) ? "Not paid" : "Pay on delivery"} <Money amount={(active.status === "cancelled" ? 0 : active.total_poisha) / 100} /></span>
          </header>
          <div className="space-y-5 p-5">
            {active.seller_orders.map((p) => <Parcel key={p.number} parcel={p} onCancel={() => setCancelling({ number: active.number, parcel: p })} />)}
            <div className="flex flex-wrap gap-3">
              {active.can_pay && <ButtonLink href={paymentPage(active.number)}>Pay again</ButtonLink>}
              {active.invoice_number && <Button variant="outline" onClick={() => void download(active.number)}><DownloadSimple size="1.25rem" aria-hidden="true" /> Invoice {active.invoice_number}</Button>}
              <Button variant="outline" disabled={!active.can_cancel} onClick={() => setCancelling({ number: active.number })}>Cancel order</Button>
              <ButtonLink href={`/track?id=${active.number}`} variant="ghost">Track page</ButtonLink>
            </div>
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
            {shown.map((o) => (
              <li key={o.id} className={cn("flex items-center gap-2 pr-3", o.id === activeId && "bg-brand-soft")}>
                <LiquidButton type="button" variant="soft" size="none" onClick={() => { setActiveId(o.id); window.scrollTo({ top: 0, behavior: "smooth" }); }} aria-current={o.id === activeId} className="min-w-0 flex-1 justify-start gap-4 rounded-none border-0 p-4 text-left font-normal">
                  <Photo src={o.image} alt="" sizes="56px" className="size-14 shrink-0 rounded-lg" />
                  <span className="min-w-0 flex-1">
                    <span className="line-clamp-1 text-[0.9375rem] font-semibold">{o.title}</span>
                    <span className="text-[0.8125rem] text-muted">{o.id} · {formatDate(o.placedAt)}</span>
                  </span>
                  {o.awaitingPayment ? <StatusChip tone="warning">Waiting for payment</StatusChip> : <StatusChip tone={statusTone[o.status]}>{statusLabel[o.status]}</StatusChip>}
                  <Money amount={o.codAmount} className="hidden w-20 text-right font-bold sm:block" />
                </LiquidButton>
                <OrderActions order={o} canCancel={canCancel(o)} onCancel={() => { setActiveId(o.id); setCancelling({ number: o.id }); }} />
              </li>
            ))}
          </ul>
        )}
      </section>

      <Modal open={Boolean(cancelling)} onOpenChange={(open) => !open && setCancelling(null)} title={cancelling?.parcel ? "Cancel this parcel?" : "Cancel this order?"}>
        <p className="text-sm text-muted">{cancelling?.parcel ? `${cancelling.parcel.number} from ${cancelling.parcel.seller_name}` : cancelling?.number} will be cancelled. {active && isOnline(active) && isPaid(active) ? "You paid online: we send the money for what you cancel back to you." : "You have not paid anything, so there is nothing to refund."}</p>
        <div className="mt-4"><TextInput label="Reason (optional)" value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Ordered by mistake" /></div>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="outline" onClick={() => setCancelling(null)}>Keep it</Button>
          <Button variant="dark" loading={busy} disabled={busy || (reason.trim().length > 0 && reason.trim().length < 3)} onClick={() => void confirmCancel()}>{cancelling?.parcel ? "Cancel parcel" : "Cancel order"}</Button>
        </div>
      </Modal>
    </div>
  );
}
