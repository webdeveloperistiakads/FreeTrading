/** Turns the public tracking answer into what the /track-order screen draws: one view per parcel. */
import { fetchTracking, timelineEvents, type TrackOut } from "@/lib/api/orders";
import { ApiError } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import type { TrackResult } from "@/lib/mock/tracking";

export const ORDER_ID_RE = /^FT-\d{6}-(\d{4}|\d{6})$/i;

const PROGRESS: Record<string, number> = {
  pending: 0.05,
  confirmed: 0.2,
  packed: 0.35,
  handed_to_courier: 0.55,
  out_for_delivery: 0.8,
  delivered: 1,
  delivery_failed: 0.8,
  returned_to_seller: 0.05,
  cancelled: 0,
};

const when = (iso: string) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", weekday: "short", hour: "numeric", minute: "2-digit", hour12: true }).format(new Date(iso));

export function toTrackViews(order: TrackOut): TrackResult[] {
  return order.shipments.map((parcel, index) => {
    const events = timelineEvents(parcel.timeline);
    const lastReached = events.map((e) => Boolean(e.at)).lastIndexOf(true);
    const finished = parcel.status === "delivered" || parcel.status === "cancelled" || parcel.status === "returned_to_seller";
    const courier = parcel.courier_name ? `${parcel.courier_name} · Tracking ${parcel.tracking_code ?? ""}` : undefined;
    return {
      id: order.order_number,
      items: parcel.item_count,
      headline: parcel.status_label,
      eta: finished ? `Parcel ${index + 1}` : `Expected by ${formatDate(order.estimated_delivery)}`,
      chip: parcel.status_label,
      progress: PROGRESS[parcel.status] ?? 0,
      from: "Seller",
      to: "You",
      steps: events.map((e, i) => ({
        key: e.key,
        title: e.label,
        detail: e.key === "with-courier" ? courier : undefined,
        time: e.at ? when(e.at) : undefined,
        state: i < lastReached || (finished && i === lastReached) ? "done" : i === lastReached ? "current" : "todo",
      })),
    };
  });
}

/** Parcels of the order, or null when the number and phone do not match an order. */
export async function lookupTracking(phone: string, id: string): Promise<TrackResult[] | null> {
  try {
    return toTrackViews(await fetchTracking(id, phone));
  } catch (error) {
    if (error instanceof ApiError && error.code === "order_not_found") return null;
    throw error;
  }
}
