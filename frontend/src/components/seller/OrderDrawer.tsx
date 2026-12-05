"use client";

import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { CheckCircle, Circle, Copy, Printer, Tag, WarningCircle } from "@phosphor-icons/react";
import { bookCourier, cancelSellerOrder, confirmOrder, downloadLabel, downloadPackingSlip, packOrder, type Courier, type SellerOrderDetail } from "@/lib/api/seller";
import { ApiError } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { StatusChip } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlays";
import { Select, TextInput } from "@/components/forms";
import { formatDateTime } from "@/lib/format";
import { tk } from "@/lib/seller/format";
import { COURIERS, courierLabel, ORDER_PILL, progress, shownPhone } from "@/lib/seller/orders";
import { ErrorState, Loading, Pill, SideDrawer, Thumb } from "./ui";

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

export interface OrderActions {
  confirm: () => void;
  pack: () => void;
  cancel: (reason: string) => void;
  book: (courier: Courier, note: string | null) => void;
  slip: () => void;
  /** The courier label, once a courier has given a tracking code. */
  label: () => void;
  /** The tracking page link, or when the courier has none, its code. */
  copy: (text: string, what: "link" | "code") => void;
}

const heading = "text-xs font-semibold uppercase tracking-wide text-muted";

export function OrderDrawerBody({ order, busy, failure, actions }: { order: SellerOrderDetail; busy: string | null; failure: string | null; actions: OrderActions }) {
  const [courier, setCourier] = useState<Courier>("pathao");
  const [note, setNote] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const can = (action: SellerOrderDetail["actions"][number]) => order.actions.includes(action);
  const shipment = order.shipment;
  const bookable = can("book_courier") && (!shipment || shipment.status === "booking_failed" || shipment.status === "cancelled");
  const courierName = shipment?.courier ?? order.courier_name;
  const tracking = shipment?.tracking_code ?? order.tracking_code;
  /** The courier's own page for this parcel, when the server could make one from the code. */
  const link = shipment?.tracking_url ?? null;
  const shipped = order.status === "handed_to_courier" || order.status === "out_for_delivery";
  const stopped = order.status === "cancelled" || order.status === "delivery_failed" || order.status === "returned_to_seller";
  const locked = busy !== null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Pill pill={ORDER_PILL[order.status]} />
        <span className="text-sm text-muted">Placed {formatDateTime(order.placed_at)}</span>
      </div>

      <section aria-label="Progress">
        <ol className="space-y-0">
          {progress(order).map((step, i, all) => (
            <li key={step.label} data-done={step.done} className="relative flex gap-3 pb-4 last:pb-0">
              {i < all.length - 1 && <span aria-hidden="true" className={`absolute left-[0.6875rem] top-6 h-[calc(100%-1.5rem)] w-px ${all[i + 1]!.done ? "bg-success" : "bg-line"}`} />}
              {step.done ? <CheckCircle size="1.4rem" weight="fill" className="shrink-0 text-success" aria-hidden="true" /> : <Circle size="1.4rem" className="shrink-0 text-muted" aria-hidden="true" />}
              <span className="text-sm">
                <span className={step.done ? "font-semibold" : "text-muted"}>{step.label}</span>
                <span className="sr-only">{step.done ? " (done)" : " (not yet)"}</span>
                {step.at && <span className="block text-xs text-muted">{formatDateTime(step.at)}</span>}
              </span>
            </li>
          ))}
        </ol>
        {stopped && (
          <p className="mt-3 flex items-start gap-2 rounded-card bg-page p-3 text-sm">
            <WarningCircle size="1.2rem" weight="fill" className="shrink-0 text-danger" aria-hidden="true" />
            <span>{order.status_label}{order.cancelled_reason ? `. Reason: ${order.cancelled_reason}` : ""}</span>
          </p>
        )}
      </section>

      <section aria-label="Customer" className="space-y-1.5">
        <h3 className={heading}>Customer</h3>
        <p className="text-sm font-semibold">{order.address.name}</p>
        <p className="text-sm">{order.address.line}, {order.address.area}, {order.address.district}</p>
        <p className="text-sm" data-phone>{shownPhone(order.address.phone, order.status)}</p>
        {order.status !== "packed" && <p className="text-xs text-muted">The whole number shows while you hand the parcel to the courier.</p>}
        {order.note && <p className="text-sm text-muted">Customer note: {order.note}</p>}
      </section>

      <section aria-label="Items" className="space-y-2">
        <h3 className={heading}>Items</h3>
        <ul className="space-y-3">
          {order.items.map((i) => (
            <li key={i.variant_id} className="flex items-center gap-3 text-sm">
              <Thumb url={i.image_url} />
              <span className="min-w-0 flex-1"><b className="block break-words">{i.product_name}</b><span className="text-xs text-muted">{i.variant_name} · {i.sku} · Qty {i.qty}</span></span>
              <b className="whitespace-nowrap">{i.line_total_display}</b>
            </li>
          ))}
        </ul>
      </section>

      <section aria-label="Money" className="rounded-card border border-line p-4">
        <dl className="space-y-2 text-sm">
          <div className="flex justify-between gap-3"><dt>Customer pays on delivery</dt><dd className="font-bold">{order.paid_online ? "Nothing: paid online" : order.cod_amount_display}</dd></div>
          {order.commission_poisha !== null && !stopped && <div className="flex justify-between gap-3"><dt className="text-muted">Freya commission</dt><dd>{tk(order.commission_poisha)}</dd></div>}
          {order.earnings_poisha !== null && !stopped && <div className="flex justify-between gap-3 border-t border-line pt-2"><dt className="font-semibold">You receive after commission</dt><dd className="font-extrabold text-success">{tk(order.earnings_poisha)}</dd></div>}
          {order.cash_collected_at && !order.paid_online && <div className="flex justify-between gap-3"><dt className="text-muted">Cash collected</dt><dd>{formatDateTime(order.cash_collected_at)}</dd></div>}
        </dl>
      </section>

      {(courierName || tracking) && (
        <section aria-label="Courier" data-shipment={shipment?.status} className="space-y-2 rounded-card bg-page p-4 text-sm">
          <p className="flex flex-wrap items-center gap-2">
            {courierName && <b>{courierLabel(courierName)}</b>}
            {shipment && <StatusChip tone={shipment.status === "booking_failed" || shipment.status === "failed" ? "danger" : "brand"}>{BOOKING[shipment.status]}</StatusChip>}
          </p>
          {tracking && <p className="break-all">Tracking code {tracking}</p>}
          {link && <p><a href={link} target="_blank" rel="noopener noreferrer" className="au-link sc-link">Open the tracking page</a></p>}
          {shipment?.error && <p role="alert" className="text-danger">{shipment.error}</p>}
          {shipment?.status === "booking_failed" && bookable && (
            <>
              <Button disabled={locked} loading={busy === "book"} onClick={() => actions.book(shipment.courier, note.trim() || null)}>Retry booking</Button>
              <p className="text-xs text-muted">Check with the courier first, so the parcel is not booked twice. You can also choose another courier below.</p>
            </>
          )}
        </section>
      )}

      {bookable && (
        <section aria-label="Courier booking" className="space-y-3">
          <Select label="Courier" value={courier} onValueChange={(v) => setCourier(v as Courier)} options={COURIERS} />
          <TextInput label="Note for the courier" optional maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
        </section>
      )}

      {cancelling && can("cancel") && (
        <form aria-label="Cannot fulfil" className="space-y-3 rounded-card border border-danger/30 p-4" onSubmit={(e) => { e.preventDefault(); if (reason.trim().length >= 3) actions.cancel(reason.trim()); }}>
          <p className="text-sm text-muted">The order is cancelled. The customer does not pay and the stock comes back to you.</p>
          <TextInput label="Reason" required maxLength={300} placeholder="For example: out of stock" value={reason} onChange={(e) => setReason(e.target.value)} autoFocus />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" variant="dark" loading={busy === "cancel"} disabled={locked || reason.trim().length < 3}>Cancel the order</Button>
            <Button type="button" variant="outline" onClick={() => setCancelling(false)}>Keep it</Button>
          </div>
        </form>
      )}

      {failure && <p role="alert" className="flex items-start gap-2 rounded-card border border-danger/30 bg-danger-soft p-3 text-sm text-danger"><WarningCircle size="1.2rem" weight="fill" className="shrink-0" aria-hidden="true" />{failure}</p>}

      <div className="flex flex-wrap gap-3 border-t border-line pt-4">
        {can("confirm") && <Button loading={busy === "confirm"} disabled={locked} onClick={actions.confirm}>Confirm order</Button>}
        {can("pack") && <Button loading={busy === "pack"} disabled={locked} onClick={actions.pack}>Mark as packed</Button>}
        {bookable && <Button loading={busy === "book"} disabled={locked} onClick={() => actions.book(courier, note.trim() || null)}>Book courier pickup</Button>}
        {shipped && link && <Button disabled={locked} onClick={() => actions.copy(link, "link")}><Copy size="1.125rem" aria-hidden="true" />Copy tracking link</Button>}
        {shipped && tracking && !link && <Button disabled={locked} onClick={() => actions.copy(tracking, "code")}><Copy size="1.125rem" aria-hidden="true" />Copy tracking code</Button>}
        {can("cancel") && !cancelling && <Button variant="outline" disabled={locked} onClick={() => setCancelling(true)}>Cannot fulfil</Button>}
        <Button variant="outline" loading={busy === "slip"} disabled={locked} onClick={actions.slip}><Printer size="1.125rem" aria-hidden="true" />Packing slip</Button>
        {shipment?.has_label && order.status !== "cancelled" && <Button variant="outline" loading={busy === "label"} disabled={locked} onClick={actions.label}><Tag size="1.125rem" aria-hidden="true" />Courier label</Button>}
      </div>
      {shipped && !tracking && <p className="text-sm text-muted">The courier has not given a tracking code.</p>}
    </div>
  );
}

/** The sheet the browser prints when the server cannot make the PDF. Only what the order says. */
function PackingSlip({ order }: { order: SellerOrderDetail }) {
  return createPortal(
    <div className="sc-slip">
      <h1>Packing slip {order.number}</h1>
      <p>Placed {formatDateTime(order.placed_at)}</p>
      <p><b>{order.address.name}</b><br />{order.address.line}<br />{order.address.area}, {order.address.district}<br />{shownPhone(order.address.phone, order.status)}</p>
      <table style={{ width: "100%", textAlign: "left" }}>
        <thead><tr><th>Item</th><th>SKU</th><th>Qty</th></tr></thead>
        <tbody>{order.items.map((i) => <tr key={i.variant_id}><td>{i.product_name} ({i.variant_name})</td><td>{i.sku}</td><td>{i.qty}</td></tr>)}</tbody>
      </table>
      <p><b>{order.paid_online ? "Paid online: collect nothing" : `Collect on delivery: ${order.cod_amount_display}`}</b></p>
    </div>,
    document.body,
  );
}

/** The server's packing slip PDF; the browser's own print view when the server has no PDF engine. */
export async function packingSlip(number: string, print: () => void = printSlip): Promise<void> {
  try {
    await downloadPackingSlip(number);
  } catch (e) {
    if (!(e instanceof ApiError) || e.code !== "pdf_unavailable") throw e;
    print();
  }
}

function printSlip() {
  document.body.setAttribute("data-printing-slip", "");
  window.addEventListener("afterprint", () => document.body.removeAttribute("data-printing-slip"), { once: true });
  window.print();
}

interface DrawerProps {
  load: (number: string) => Promise<SellerOrderDetail>;
  onChanged: () => void;
}

/** One order beside the list. `number` null means closed. */
export function OrderDrawer({ number, load, onClose, onChanged }: DrawerProps & { number: string | null; onClose: () => void }) {
  return (
    <SideDrawer open={number !== null} onClose={onClose} title={number ? `Order ${number}` : "Order"}>
      {number && <OrderContent key={number} number={number} load={load} onChanged={onChanged} />}
    </SideDrawer>
  );
}

function OrderContent({ number, load, onChanged }: DrawerProps & { number: string }) {
  const [order, setOrder] = useState<SellerOrderDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const push = useToast((s) => s.push);

  const read = useCallback(async () => {
    try {
      setOrder(await load(number));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [number, load]);
  useEffect(() => void read(), [read]);

  // While the courier is being asked, look again every few seconds.
  const waiting = order?.shipment?.status === "booking" || order?.shipment?.status === "sending";
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => void read(), 2000);
    return () => clearInterval(timer);
  }, [waiting, read]);

  /** One change at a time: a toast when it worked, the server's words in the drawer when it did not. */
  const act = async (name: string, job: () => Promise<SellerOrderDetail | void>, done?: string) => {
    setBusy(name);
    setFailure(null);
    try {
      const next = await job();
      if (next) setOrder(next);
      if (done) {
        push(done);
        onChanged();
      }
    } catch (e) {
      setFailure((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const actions: OrderActions = {
    confirm: () => void act("confirm", () => confirmOrder(number), "Order confirmed"),
    pack: () => void act("pack", () => packOrder(number), "Marked as packed"),
    cancel: (reason) => void act("cancel", () => cancelSellerOrder(number, reason), "Order cancelled"),
    book: (courier, note) => void act("book", async () => { await bookCourier(number, { courier, note }); await read(); }, "Courier requested"),
    slip: () => void act("slip", () => packingSlip(number)),
    label: () => void act("label", () => downloadLabel(number)),
    copy: (text, what) => void navigator.clipboard.writeText(text).then(() => push(what === "link" ? "Tracking link copied" : "Tracking code copied"), () => setFailure(`Copy did not work. The tracking ${what} is ${text}`)),
  };

  return order ? (
    <>
      {/* keyed by status: forms start empty again after a change */}
      <OrderDrawerBody key={order.status} order={order} busy={busy} failure={failure ?? error} actions={actions} />
      <PackingSlip order={order} />
    </>
  ) : error ? <ErrorState message={error} onRetry={() => void read()} /> : <Loading rows={4} />;
}
