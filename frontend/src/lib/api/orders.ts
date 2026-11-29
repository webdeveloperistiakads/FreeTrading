/**
 * Orders, invoices and public tracking (backend Phase 4), mapped to the shapes the UI uses.
 */
import type { InvoiceDocument } from "@/lib/invoice/model";
import type { Order, OrderEvent, OrderStatus } from "@/types";
import type { components } from "./schema";
import { api } from "./client";
import { send } from "./cart";
import { toPath } from "./catalog";

export type OrderDetail = components["schemas"]["OrderDetail"];
export type SellerOrder = components["schemas"]["SellerOrderOut"];
export type OrderSummary = components["schemas"]["OrderSummary"];
export type TrackOut = components["schemas"]["TrackOut"];
type Timeline = components["schemas"]["TimelineEvent"][];
type ParcelStatus = SellerOrder["status"];

const taka = (poisha: number) => poisha / 100;

/** "out_for_delivery" -> "out-for-delivery"; the courier statuses get the UI's names. */
export function uiStatus(status: OrderDetail["status"] | ParcelStatus): OrderStatus {
  const names: Record<string, OrderStatus> = { processing: "packed", handed_to_courier: "shipped", returned_to_seller: "returned" };
  return names[status] ?? (status.replace(/_/g, "-") as OrderStatus);
}

const STEPS: { key: OrderEvent["key"]; status: ParcelStatus; label: string }[] = [
  { key: "placed", status: "pending", label: "Order placed" },
  { key: "confirmed", status: "confirmed", label: "Confirmed" },
  { key: "packed", status: "packed", label: "Packed" },
  { key: "with-courier", status: "handed_to_courier", label: "With courier" },
  { key: "out-for-delivery", status: "out_for_delivery", label: "Out for delivery" },
  { key: "delivered", status: "delivered", label: "Delivered" },
];

/** The timeline of one parcel: reached steps carry their time. Cancelled or failed parcels end there. */
export function timelineEvents(timeline: Timeline): OrderEvent[] {
  const at = new Map(timeline.map((e) => [e.status, e.at]));
  const end = timeline.find((e) => e.status === "cancelled" || e.status === "delivery_failed" || e.status === "returned_to_seller");
  if (end) {
    const reached = STEPS.filter((s) => at.has(s.status)).map((s) => ({ key: s.key, label: s.label, at: at.get(s.status) }));
    const last = timeline[timeline.length - 1]!;
    return [...reached, { key: last.status === "cancelled" ? "cancelled" : "failed", label: last.label, at: last.at }];
  }
  return STEPS.map((s) => ({ key: s.key, label: s.label, at: at.get(s.status) }));
}

export function toOrderRow(o: OrderSummary): Order {
  return {
    id: o.number,
    phone: "",
    sellerSlug: "",
    title: o.item_count > 1 ? `${o.first_item_name} and ${o.item_count - 1} more` : o.first_item_name,
    status: uiStatus(o.status),
    codAmount: taka(o.total_poisha),
    placedAt: o.placed_at,
    events: [],
    image: toPath(o.first_item_image_url),
    invoiceNo: o.invoice_number ?? undefined,
    parcelCount: o.parcel_count,
    awaitingPayment: o.awaiting_payment,
  };
}

/** The newest orders of the logged in customer (up to 50). */
export async function listOrders(): Promise<Order[]> {
  const page = await send(() => api.GET("/api/v1/orders", { params: { query: { limit: 50 } } }));
  return page.items.map(toOrderRow);
}

export const fetchOrder = (number: string) => send(() => api.GET("/api/v1/orders/{number}", { params: { path: { number } } }));

export const cancelOrder = (number: string, reason: string, sellerOrderNumber?: string) =>
  send(() => api.POST("/api/v1/orders/{number}/cancel", { params: { path: { number } }, body: { reason, seller_order_number: sellerOrderNumber ?? null } }));

/** Saves the invoice PDF the server made (a link that works for 5 minutes). */
export async function downloadServerInvoice(number: string): Promise<void> {
  const link = await send(() => api.GET("/api/v1/orders/{number}/invoice", { params: { path: { number } } }));
  const a = document.createElement("a");
  a.href = link.url;
  a.download = `Freya-Invoice-${link.invoice_number}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

export const fetchTracking = (orderNumber: string, phone: string) =>
  send(() => api.POST("/api/v1/track", { body: { order_number: orderNumber.trim(), phone: phone.trim() } }));

export const isOnline = (o: OrderDetail) => Boolean(o.payment && o.payment.method !== "cod");
/** The money is in: collected by the rider, or paid online (a later refund does not change that). */
export const isPaid = (o: OrderDetail) => o.payment?.status === "collected" || (isOnline(o) && !o.awaiting_payment && (o.payment?.status === "paid" || o.payment?.status === "refunded"));

/** The on-screen invoice, from the order the server holds (cancelled parcels left out). */
export function toInvoiceDocument(o: OrderDetail): InvoiceDocument {
  const live = o.seller_orders.filter((p) => p.status !== "cancelled");
  const parcels = live.length ? live : o.seller_orders;
  const items = parcels.flatMap((p) =>
    p.items.map((i) => ({
      sku: i.sku,
      title: i.product_name,
      variant: i.variant_name,
      returnDays: i.return_days,
      qty: i.qty,
      unitPrice: taka(i.list_price_poisha),
      discount: taka((i.list_price_poisha - i.unit_price_poisha) * i.qty),
      amount: taka(i.line_total_poisha),
      image: toPath(i.image_url),
    })),
  );
  const subtotal = items.reduce((s, i) => s + i.unitPrice * i.qty, 0);
  const discount = items.reduce((s, i) => s + i.discount, 0) + taka(o.discount_poisha);
  const first = parcels[0]!;
  const due = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${o.estimated_delivery}T00:00:00Z`));
  return {
    invoiceNo: o.invoice_number ?? "",
    issuedAt: o.placed_at,
    orderNo: o.number,
    orderIds: [o.number],
    status: o.status === "cancelled" ? "cancelled" : isPaid(o) ? "paid" : "due",
    online: isOnline(o),
    paymentReference: isOnline(o) && isPaid(o) ? o.payment?.reference : null,
    customer: { name: o.address.name, phone: o.address.phone, address: o.address.line, area: o.address.area, district: o.address.district },
    zone: o.delivery_zone === "inside_dhaka" ? "inside" : "outside",
    seller: {
      name: first.seller_name,
      kyc: false,
      sellerId: first.number,
      area: "",
      courier: first.courier_name ?? "",
      parcels: parcels.length,
      moreSellers: parcels.length - 1,
    },
    items,
    subtotal,
    discount,
    delivery: taka(o.delivery_fee_poisha),
    total: taka(o.total_poisha),
    estDelivery: due,
    paymentMethod: o.payment?.method === "bkash" ? "bKash" : o.payment?.method === "nagad" ? "Nagad" : "Cash on delivery",
    vatRateBps: o.invoice_vat_rate_bps,
    prescription: items.length > 0 && parcels.some((p) => p.items.some((i) => i.needs_prescription)),
  };
}
