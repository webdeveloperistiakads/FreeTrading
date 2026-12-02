"use client";

/** One return, for the customer, the shop and the admin. The server says which buttons may show. */
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { StatusChip } from "@/components/ui/primitives";
import { TextArea } from "@/components/forms";
import { useAction } from "@/components/seller/parts";
import { REASONS, type ReturnDetail, type ReturnStatus } from "@/lib/api/returns";

export const RETURN_STATUS: Record<ReturnStatus, string> = {
  requested: "Waiting for a decision",
  approved: "Approved",
  rejected: "Rejected",
  pickup_booked: "Pickup booked",
  received: "Item received",
  refunded: "Refunded",
  closed: "Closed",
};
export const ReturnChip = ({ status }: { status: ReturnStatus }) => (
  <StatusChip tone={status === "rejected" ? "danger" : status === "requested" ? "warning" : status === "refunded" || status === "closed" ? "success" : "brand"}>{RETURN_STATUS[status]}</StatusChip>
);

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Dhaka" });

export interface ReturnActions {
  approve?: (number: string) => Promise<unknown>;
  reject?: (number: string, reason: string) => Promise<unknown>;
  receive?: (number: string) => Promise<unknown>;
  bookPickup?: (number: string) => Promise<unknown>;
}

/** `inDrawer`: the drawer already has the title, and the reader is the shop, so the shop's own name gives way to the customer's (`customer`). */
export function ReturnPanel({ data, actions = {}, onChange, inDrawer, customer }: { data: ReturnDetail; actions?: ReturnActions; onChange?: () => unknown; inDrawer?: boolean; customer?: string }) {
  const { busy, run } = useAction();
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const act = (key: string, step: () => Promise<unknown>, done: string) => run(key, async () => { await step(); await onChange?.(); }, done);

  return (
    <article className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          {!inDrawer && <h2 className="text-[1.5rem]">Return {data.number}</h2>}
          <p className="text-sm text-muted">Order {data.seller_order_number} · {inDrawer ? customer ?? "" : data.shop_name}{inDrawer && !customer ? "" : " · "}asked {when(data.created_at)}</p>
        </div>
        <ReturnChip status={data.status} />
      </header>
      <div className="rounded-card border border-line bg-surface p-4 text-sm">
        <ul className="divide-y divide-line">
          {data.items.map((i) => (
            <li key={i.order_item_id} className="flex flex-wrap justify-between gap-2 py-2">
              <span>{i.name} × {i.qty}</span>
              {i.refund_poisha > 0 && <b>Refund {i.refund_display}</b>}
            </li>
          ))}
        </ul>
        <p className="mt-3"><b>Why:</b> {REASONS[data.reason]}{data.description && ` — ${data.description}`}</p>
        <p><b>Wants:</b> {data.resolution === "replacement" ? "a replacement" : `a refund by ${data.refund_method}`}</p>
        {data.status === "requested" && <p><b>The shop decides until:</b> {when(data.seller_deadline)}</p>}
        {data.decision_reason && <p><b>Reason for the decision:</b> {data.decision_reason}</p>}
        {data.pickup_courier && data.status !== "rejected" && (
          <p><b>Pickup:</b> {data.pickup_courier === "manual" ? "the shop collects it" : data.pickup_tracking_code ? `${data.pickup_courier} · ${data.pickup_tracking_code}` : `${data.pickup_courier} (being booked)`}</p>
        )}
        {data.pickup_error && <p role="alert" className="text-danger">The pickup could not be booked: {data.pickup_error}</p>}
      </div>
      {data.photo_urls.length > 0 && (
        <div className="flex flex-wrap gap-3">
          {data.photo_urls.map((u, i) => (
            <a key={u} href={u} target="_blank" rel="noopener noreferrer">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={u} alt={`Return photo ${i + 1}`} className="size-32 rounded-card border border-line object-cover" />
            </a>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-3">
        {data.can_approve && actions.approve && <Button loading={busy === "approve"} disabled={busy !== null} onClick={() => void act("approve", () => actions.approve!(data.number), "Return approved")}>Approve return</Button>}
        {data.can_reject && actions.reject && <Button variant="outline" disabled={busy !== null} onClick={() => setRejecting(true)}>Reject</Button>}
        {data.can_book_pickup && actions.bookPickup && <Button variant="outline" loading={busy === "pickup"} onClick={() => void act("pickup", () => actions.bookPickup!(data.number), "Asking the courier again")}>Book pickup again</Button>}
        {data.can_receive && actions.receive && <Button loading={busy === "receive"} disabled={busy !== null} onClick={() => void act("receive", () => actions.receive!(data.number), "Item received: stock added back")}>Mark item received</Button>}
      </div>
      {actions.receive && data.can_receive && <p className="text-xs text-muted">Press only when the item is back: it goes into stock{data.resolution === "refund" ? " and the refund is made" : ""}.</p>}
      <Modal open={rejecting} onOpenChange={setRejecting} title="Reject this return?">
        <form className="grid gap-4" onSubmit={(e) => {
          e.preventDefault();
          if (reason.trim().length < 3) return;
          void act("reject", () => actions.reject!(data.number, reason.trim()), "Return rejected").then((ok) => ok && setRejecting(false));
        }}>
          <TextArea label="Reason" required maxLength={300} hint="The customer is told this." value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="flex justify-end gap-3">
            <Button type="button" variant="outline" onClick={() => setRejecting(false)}>Close</Button>
            <Button type="submit" loading={busy === "reject"} disabled={reason.trim().length < 3 || busy !== null}>Reject return</Button>
          </div>
        </form>
      </Modal>
    </article>
  );
}
