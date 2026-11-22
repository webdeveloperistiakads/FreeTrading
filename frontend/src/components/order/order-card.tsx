"use client";

import { Money } from "@/components/ui/money";
import { OrderTimeline, StatusChip } from "@/components/ui/primitives";
import { formatDate } from "@/lib/format";
import type { Order, OrderStatus } from "@/types";

export const statusLabel: Record<OrderStatus, string> = {
  confirmed: "Confirmed",
  packed: "Packed",
  "out-for-delivery": "Out for delivery",
  delivered: "Delivered",
  "return-in-progress": "Return in progress",
};

export const statusTone: Record<OrderStatus, "success" | "warning" | "danger" | "brand" | "neutral"> = {
  confirmed: "neutral",
  packed: "warning",
  "out-for-delivery": "brand",
  delivered: "success",
  "return-in-progress": "danger",
};

/** Result card used by /track. */
export function TrackResult({ order }: { order: Order }) {
  return (
    <section aria-label={`Order ${order.id}`} className="overflow-hidden rounded-card border border-line bg-surface">
      <header className="flex flex-wrap items-center justify-between gap-3 bg-slate p-5 text-white">
        <div>
          <div className="text-xs text-white/70">Order</div>
          <div className="text-lg font-bold">{order.id}</div>
          <div className="text-sm text-white/80">{order.title}</div>
        </div>
        <StatusChip tone={statusTone[order.status]} className="bg-surface text-ink">{statusLabel[order.status]}</StatusChip>
      </header>
      <div className="space-y-6 p-5">
        <div className="overflow-x-auto"><div className="min-w-[560px]"><OrderTimeline events={order.events} orientation="horizontal" /></div></div>
        <dl className="grid gap-3 text-sm sm:grid-cols-3">
          <div className="rounded-card bg-page p-3"><dt className="text-xs text-muted">Courier</dt><dd className="font-semibold">{order.courier ?? "Assigned after packing"}</dd></div>
          <div className="rounded-card bg-page p-3"><dt className="text-xs text-muted">Pay on delivery</dt><dd><Money amount={order.codAmount} className="font-bold text-brand" /></dd></div>
          <div className="rounded-card bg-page p-3"><dt className="text-xs text-muted">{order.status === "delivered" ? "Placed" : "Expected"}</dt><dd className="font-semibold">{order.status === "delivered" ? formatDate(order.placedAt) : (order.eta ?? "1–3 days")}</dd></div>
        </dl>
      </div>
    </section>
  );
}
