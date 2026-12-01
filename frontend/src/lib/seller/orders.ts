/** How a parcel of the API is shown on the Orders screens. */
import type { Courier, ParcelStatus, SellerOrderDetail, SellerOrderRow } from "@/lib/api/seller";

export type Tone = "neutral" | "warning" | "success" | "danger" | "brand";

export const ORDER_PILL: Record<ParcelStatus, [string, Tone]> = {
  pending: ["New", "warning"],
  confirmed: ["To pack", "brand"],
  packed: ["Packed", "brand"],
  handed_to_courier: ["Shipped", "neutral"],
  out_for_delivery: ["Out for delivery", "neutral"],
  delivered: ["Delivered", "success"],
  cancelled: ["Cancelled", "neutral"],
  delivery_failed: ["Delivery failed", "danger"],
  returned_to_seller: ["Returned", "danger"],
};

export const ORDER_FILTERS = {
  All: null,
  New: ["pending"],
  "To pack": ["confirmed", "packed"],
  Shipped: ["handed_to_courier", "out_for_delivery"],
  Delivered: ["delivered"],
} as const satisfies Record<string, readonly ParcelStatus[] | null>;
export type OrderFilter = keyof typeof ORDER_FILTERS;

/** The filter pill, then the search words against the order number and the customer's name. */
export function findOrders(orders: SellerOrderRow[], filter: OrderFilter, search: string): SellerOrderRow[] {
  const statuses: readonly ParcelStatus[] | null = ORDER_FILTERS[filter];
  const words = search.trim().toLowerCase();
  return orders.filter(
    (o) => (!statuses || statuses.includes(o.status)) && (!words || o.number.toLowerCase().includes(words) || o.customer_name.toLowerCase().includes(words)),
  );
}

export const COURIERS: { value: Courier; label: string }[] = [
  { value: "pathao", label: "Pathao" },
  { value: "steadfast", label: "Steadfast" },
  { value: "redx", label: "RedX" },
  { value: "manual", label: "My own delivery" },
];
export const courierLabel = (value: string) => COURIERS.find((c) => c.value === value)?.label ?? value;

/** 01712345678 -> "017••••••78". The whole number is only for the courier handover (a packed parcel). */
export function shownPhone(phone: string, status: ParcelStatus): string {
  if (status === "packed") return phone;
  return phone.length > 5 ? `${phone.slice(0, 3)}${"•".repeat(phone.length - 5)}${phone.slice(-2)}` : "•••••";
}

export interface Step {
  label: string;
  done: boolean;
  at: string | null;
}

/** How far along the four steps a status is. */
const RANK: Record<ParcelStatus, number> = {
  pending: 0,
  confirmed: 0,
  packed: 1,
  handed_to_courier: 2,
  out_for_delivery: 2,
  delivered: 3,
  cancelled: 0,
  delivery_failed: 2,
  returned_to_seller: 2,
};

/** Order placed, Packed and ready, Handed to courier, Delivered. A step is done when the history or the status says so. */
export function progress(order: Pick<SellerOrderDetail, "status" | "placed_at" | "timeline">): Step[] {
  const at = (status: ParcelStatus) => order.timeline.find((e) => e.status === status)?.at ?? null;
  return (
    [
      ["Order placed", order.placed_at],
      ["Packed and ready", at("packed")],
      ["Handed to courier", at("handed_to_courier")],
      ["Delivered", at("delivered")],
    ] as const
  ).map(([label, when], i) => ({ label, at: when, done: i === 0 || when !== null || RANK[order.status] >= i }));
}
