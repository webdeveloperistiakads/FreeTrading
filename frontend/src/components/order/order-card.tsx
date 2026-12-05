"use client";

import { OrderTimeline, StatusChip } from "@/components/ui/primitives";
import { timelineEvents, uiStatus, type TrackOut } from "@/lib/api/orders";
import { formatDate } from "@/lib/format";
import type { OrderStatus } from "@/types";

export const statusLabel: Record<OrderStatus, string> = {
  pending: "Order placed",
  confirmed: "Confirmed",
  packed: "Being prepared",
  shipped: "With the courier",
  "out-for-delivery": "Out for delivery",
  "partially-delivered": "Partly delivered",
  delivered: "Delivered",
  "delivery-failed": "Delivery failed",
  returned: "Returned",
  "return-in-progress": "Return in progress",
  cancelled: "Cancelled",
};

export const statusTone: Record<OrderStatus, "success" | "warning" | "danger" | "brand" | "neutral"> = {
  pending: "neutral",
  confirmed: "neutral",
  packed: "warning",
  shipped: "brand",
  "out-for-delivery": "brand",
  "partially-delivered": "brand",
  delivered: "success",
  "delivery-failed": "danger",
  returned: "neutral",
  "return-in-progress": "danger",
  cancelled: "neutral",
};

/** Result card used by /track. Public: no name, address or money. */
export function TrackResult({ order }: { order: TrackOut }) {
  const status = uiStatus(order.status);
  return (
    <section aria-label={`Order ${order.order_number}`} className="overflow-hidden rounded-card border border-line bg-surface">
      <header className="flex flex-wrap items-center justify-between gap-3 bg-slate p-5 text-white">
        <div>
          <div className="text-xs text-white/70">Order</div>
          <div className="text-lg font-bold">{order.order_number}</div>
          <div className="text-sm text-white/80">{order.status === "delivered" || order.status === "cancelled" ? order.status_label : `Expected by ${formatDate(order.estimated_delivery)}`}</div>
        </div>
        <StatusChip tone={statusTone[status]} className="bg-surface text-ink">{order.status_label}</StatusChip>
      </header>
      <div className="space-y-6 p-5">
        {order.shipments.map((s, i) => (
          <div key={s.number} className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <b>Parcel {i + 1} · {s.item_count} item{s.item_count > 1 ? "s" : ""}</b>
              <span className="text-muted">{s.courier_name ? `${s.courier_name} · ${s.tracking_code ?? ""}` : s.status_label}</span>
            </div>
            <div className="overflow-x-auto"><div className="min-w-[35rem]"><OrderTimeline events={timelineEvents(s.timeline)} orientation="horizontal" /></div></div>
          </div>
        ))}
      </div>
    </section>
  );
}
