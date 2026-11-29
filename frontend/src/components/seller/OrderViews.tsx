"use client";

import { useCallback, useEffect, useState } from "react";
import { Link } from "@/lib/view-transitions";
import {
  bookCourier, cancelSellerOrder, confirmOrder, downloadLabel, fetchSellerOrder, listSellerOrders, packOrder,
  type Courier, type ParcelStatus, type SellerOrderDetail,
} from "@/lib/api/seller";
import { timelineEvents } from "@/lib/api/orders";
import { toPath } from "@/lib/api/catalog";
import { formatDate } from "@/lib/format";
import { Select, TextInput } from "@/components/forms";
import { Button, ButtonLink } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { Photo } from "@/components/ui/photo";
import { EmptyState, OrderTimeline, SegmentedControl, StatusChip } from "@/components/ui/primitives";
import { DownloadSimple } from "@/components/ui/icons";
import { Card, PageHead, ParcelChip, useAction, useLoad } from "./parts";

const TABS: Record<string, ParcelStatus | undefined> = {
  All: undefined,
  "To confirm": "pending",
  "To pack": "confirmed",
  Packed: "packed",
  "With courier": "handed_to_courier",
  Delivered: "delivered",
  Cancelled: "cancelled",
};

export function SellerOrdersView() {
  const [tab, setTab] = useState("All");
  const load = useCallback(() => listSellerOrders(TABS[tab]), [tab]);
  const { data, setData, placeholder } = useLoad(load);
  const { busy, run } = useAction();
  return (
    <>
      <PageHead title="Orders" />
      <SegmentedControl label="Filter orders" options={Object.keys(TABS)} value={tab} onChange={(v) => { setData(null); setTab(v); }} />
      {placeholder}
      {data && (data.items.length === 0 ? <EmptyState title="No orders here" body="New orders appear here as customers place them." /> : (
        <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
          {data.items.map((o) => (
            <li key={o.number}>
              <Link href={`/seller/orders/${o.number}`} className="flex items-center gap-4 p-4 hover:bg-page">
                <Photo src={toPath(o.first_item_image_url)} alt="" sizes="56px" className="size-14 shrink-0 rounded-lg" />
                <span className="min-w-0 flex-1">
                  <span className="line-clamp-1 font-semibold">{o.number} · {o.first_item_name}</span>
                  <span className="text-xs text-muted">{o.customer_name} · {o.area}, {o.district} · {o.item_count} item{o.item_count === 1 ? "" : "s"} · {formatDate(o.placed_at)}</span>
                </span>
                <ParcelChip status={o.status} />
                <b className="hidden w-24 text-right sm:block">{o.paid_online ? "Paid online" : o.cod_amount_display}</b>
              </Link>
            </li>
          ))}
        </ul>
      ))}
      {data?.next_cursor && (
        <Button variant="outline" loading={busy === "more"} onClick={() => void run("more", async () => {
          const next = await listSellerOrders(TABS[tab], data.next_cursor!);
          setData({ items: [...data.items, ...next.items], next_cursor: next.next_cursor });
        })}>Load more</Button>
      )}
    </>
  );
}

const COURIERS = [
  { value: "pathao", label: "Pathao" },
  { value: "steadfast", label: "Steadfast" },
  { value: "redx", label: "RedX" },
  { value: "manual", label: "My own delivery" },
];
const BOOKING = {
  booking: "Asking the courier…",
  sending: "Asking the courier…",
  booked: "Booked, waiting for pickup",
  booking_failed: "Booking failed",
  picked: "Picked up",
  in_transit: "On the way",
  out_for_delivery: "Out for delivery",
  delivered: "Delivered",
  failed: "Delivery failed",
  returned: "Returned",
  cancelled: "Booking cancelled",
} as const;

export function SellerOrderView({ number }: { number: string }) {
  const load = useCallback(() => fetchSellerOrder(number), [number]);
  const { data: order, setData, reload, placeholder } = useLoad<SellerOrderDetail>(load);
  const [courier, setCourier] = useState("pathao");
  const [note, setNote] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const { busy, run } = useAction();

  // While the courier is being asked, look again every few seconds.
  const waiting = order?.shipment?.status === "booking" || order?.shipment?.status === "sending";
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => void reload(), 2000);
    return () => clearInterval(timer);
  }, [waiting, reload]);

  if (!order) return <><PageHead title={number} />{placeholder}</>;
  const can = (action: SellerOrderDetail["actions"][number]) => order.actions.includes(action);
  const shipment = order.shipment;
  const bookable = can("book_courier") && (!shipment || shipment.status === "booking_failed" || shipment.status === "cancelled");

  return (
    <>
      <PageHead title={order.number} text={`Placed ${formatDate(order.placed_at)}`} action={<ParcelChip status={order.status} />} />
      <Card label="Next step" title="Next step">
        <div className="flex flex-wrap gap-3">
          {can("confirm") && <Button loading={busy === "confirm"} disabled={busy !== null} onClick={() => void run("confirm", async () => setData(await confirmOrder(number)), "Order confirmed")}>Confirm order</Button>}
          {can("pack") && <Button loading={busy === "pack"} disabled={busy !== null} onClick={() => void run("pack", async () => setData(await packOrder(number)), "Marked as packed")}>Mark as packed</Button>}
          {shipment?.has_label && order.status !== "cancelled" && <Button variant="outline" loading={busy === "label"} onClick={() => void run("label", () => downloadLabel(number))}><DownloadSimple size="1.125rem" aria-hidden="true" />Download label</Button>}
          {can("cancel") && <Button variant="ghost" onClick={() => setCancelling(true)}>Cancel order</Button>}
          {order.actions.length === 0 && !shipment?.has_label && <p className="text-sm text-muted">Nothing to do on this order.</p>}
        </div>
        {bookable && (
          <div className="grid items-end gap-3 sm:grid-cols-[14rem_minmax(0,1fr)_auto]">
            <Select label="Courier" value={courier} onValueChange={setCourier} options={COURIERS} />
            <TextInput label="Note for the courier" optional maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
            <Button loading={busy === "book"} disabled={busy !== null}
              onClick={() => void run("book", async () => { await bookCourier(number, { courier: courier as Courier, note: note.trim() || null }); await reload(); }, "Courier requested")}>Book courier</Button>
          </div>
        )}
        {shipment && (
          <div data-shipment={shipment.status} className="flex flex-wrap items-center gap-2 rounded-card bg-page p-4 text-sm">
            <b>{COURIERS.find((c) => c.value === shipment.courier)?.label}</b>
            <StatusChip tone={shipment.status === "booking_failed" ? "danger" : "brand"}>{BOOKING[shipment.status]}</StatusChip>
            {shipment.tracking_code && <span>Tracking {shipment.tracking_code}</span>}
            <span className="text-muted">{order.paid_online ? "Paid online: collect nothing" : `Collect ${shipment.cod_amount_display}`}</span>
            {shipment.error && <span role="alert" className="w-full text-danger">{shipment.error}</span>}
            {shipment.status === "booking_failed" && can("book_courier") && (
              <div className="flex w-full flex-wrap items-center gap-3">
                <Button size="sm" loading={busy === "retry"} disabled={busy !== null}
                  onClick={() => void run("retry", async () => { await bookCourier(number, { courier: shipment.courier, note: note.trim() || null }); await reload(); }, "Courier requested again")}>Retry booking</Button>
                <span className="text-xs text-muted">Check with the courier first, so the parcel is not booked twice. You can also choose another courier above.</span>
              </div>
            )}
          </div>
        )}
      </Card>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Deliver to">
          <p className="text-sm"><b>{order.address.name}</b><br />{order.address.phone}<br />{order.address.line}<br />{order.address.area}, {order.address.district}</p>
          {order.note && <p className="text-sm text-muted">Customer note: {order.note}</p>}
        </Card>
        <Card title="Money">
          <dl className="space-y-1.5 text-sm">
            <div className="flex justify-between"><dt className="text-muted">Goods</dt><dd>{order.subtotal_display}</dd></div>
            <div className="flex justify-between font-bold"><dt>Rider collects</dt><dd>{order.paid_online ? "Nothing: paid online" : order.cod_amount_display}</dd></div>
            {order.cash_collected_at && !order.paid_online && <div className="flex justify-between text-success"><dt>Cash collected</dt><dd>{formatDate(order.cash_collected_at)}</dd></div>}
            {order.commission_poisha !== null && <div className="flex justify-between"><dt className="text-muted">Freya commission</dt><dd>Tk {(order.commission_poisha / 100).toLocaleString("en-US")}</dd></div>}
            {order.earnings_poisha !== null && <div className="flex justify-between"><dt className="text-muted">You earn on the goods</dt><dd>Tk {(order.earnings_poisha! / 100).toLocaleString("en-US")}</dd></div>}
          </dl>
        </Card>
      </div>
      <Card title="Items">
        <ul className="space-y-3">
          {order.items.map((i) => (
            <li key={i.variant_id} className="flex items-center gap-3 text-sm">
              <Photo src={toPath(i.image_url)} alt="" sizes="48px" className="size-12 shrink-0 rounded-lg" />
              <span className="min-w-0 flex-1"><b className="line-clamp-1">{i.product_name}</b><span className="text-xs text-muted">{i.variant_name} · {i.sku} · Qty {i.qty}</span></span>
              <b>{i.line_total_display}</b>
            </li>
          ))}
        </ul>
      </Card>
      <Card title="History">
        <div className="overflow-x-auto"><div className="min-w-[35rem]"><OrderTimeline events={timelineEvents(order.timeline)} orientation="horizontal" /></div></div>
        {order.cancelled_reason && <p className="text-sm text-muted">Reason: {order.cancelled_reason}</p>}
      </Card>
      <div className="flex gap-3">
        <ButtonLink href="/seller/orders" variant="outline">Back to orders</ButtonLink>
        <Button variant="ghost" onClick={() => void reload()}>Refresh</Button>
      </div>
      <Modal open={cancelling} onOpenChange={setCancelling} title="Cancel this order?">
        <p className="text-sm text-muted">The customer will not pay for it and the stock comes back to you.</p>
        <div className="mt-4"><TextInput label="Reason" required maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Out of stock" /></div>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="outline" onClick={() => setCancelling(false)}>Keep it</Button>
          <Button variant="dark" loading={busy === "cancel"} disabled={reason.trim().length < 3 || busy !== null}
            onClick={() => void run("cancel", async () => { setData(await cancelSellerOrder(number, reason.trim())); setCancelling(false); }, "Order cancelled")}>Cancel order</Button>
        </div>
      </Modal>
    </>
  );
}
