/** Pure business rules: delivery fees, parcels, vouchers, flash-sale math. Unit-tested in tests/pricing.test.ts. */
import { FREE_DELIVERY_AT, FREE_DELIVERY_THRESHOLD, site } from "@/config/site";
import type { CartItem, Product, Voucher } from "@/types";

export const isDhakaCity = (district: string) => district.trim().toLowerCase() === "dhaka";

/** One fee per order (the backend's rule), in taka. The numbers come from the server through setDeliveryFees;
 * the ones in config/site.ts show until then, and on a site without an API. Checkout always uses the server's price. */
export const deliveryFees: { dhaka: number; outside: number } = { ...site.deliveryFee };
export function setDeliveryFees(insidePoisha: number, outsidePoisha: number) {
  deliveryFees.dhaka = insidePoisha / 100;
  deliveryFees.outside = outsidePoisha / 100;
}
export const deliveryFee = (district: string) => (isDhakaCity(district) ? deliveryFees.dhaka : deliveryFees.outside);

/** The two delivery areas the shopper can choose between. */
export type Zone = "inside" | "outside";
export const zoneOfDistrict = (district: string): Zone => (isDhakaCity(district) ? "inside" : "outside");
export const zoneFee = (zone: Zone) => (zone === "inside" ? deliveryFees.dhaka : deliveryFees.outside);
export const zoneName = (zone: Zone) => (zone === "inside" ? "Inside Dhaka" : "Outside Dhaka");
/** [minDays, maxDays] per zone: 1–2 days inside Dhaka, 3–5 days outside. */
export const zoneEtaDays = (zone: Zone): [number, number] => (zone === "inside" ? [1, 2] : [3, 5]);
const isZone = (x: string): x is Zone => x === "inside" || x === "outside";
/** Fee for either a zone ("inside" | "outside") or a district name. */
const feeFor = (zoneOrDistrict: string) => (isZone(zoneOrDistrict) ? zoneFee(zoneOrDistrict) : deliveryFee(zoneOrDistrict));

/** [minDays, maxDays] for the ETA. */
export const etaDays = (district: string): [number, number] => (isDhakaCity(district) ? [1, 3] : [3, 5]);

export const etaLabel = (district: string) => (isDhakaCity(district) ? site.eta.dhaka : site.eta.outside);

/** "11–12 Nov" style range, computed from a start date. */
export function etaRange(districtOrZone: string, from: Date = new Date()): string {
  const [a, b] = isZone(districtOrZone) ? zoneEtaDays(districtOrZone) : etaDays(districtOrZone);
  const d1 = new Date(from.getTime() + a * 86400000);
  const d2 = new Date(from.getTime() + b * 86400000);
  const fmt = (d: Date, month: boolean) =>
    new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", day: "numeric", ...(month ? { month: "short" } : {}) }).format(d);
  const sameMonth = fmt(d1, true).split(" ")[1] === fmt(d2, true).split(" ")[1];
  return sameMonth ? `${fmt(d1, false)}–${fmt(d2, true)}` : `${fmt(d1, true)} – ${fmt(d2, true)}`;
}

/** Flash-sale stock bar: sold / (sold + left), as a 0–100 percentage. */
export const stockPercent = (sold: number, left: number) => (sold + left === 0 ? 0 : Math.round((sold / (sold + left)) * 100));

/** The most of one item an order may hold. */
export const MAX_LINE_QTY = 10;
/** Max quantity a customer can order of a product (flash-sale limit, otherwise 10). */
export const maxQty = (p: Pick<Product, "flash">) => (p.flash ? Math.min(p.flash.maxPerOrder, p.flash.left, MAX_LINE_QTY) : MAX_LINE_QTY);

export interface CartLine {
  item: CartItem;
  product: Product;
}

export interface Parcel {
  sellerSlug: string;
  lines: CartLine[];
  subtotal: number;
  delivery: number;
}

/** One parcel per seller. The second argument is a zone ("inside" | "outside") or a district name. */
export function splitParcels(lines: CartLine[], zoneOrDistrict: string): Parcel[] {
  const bySeller = new Map<string, CartLine[]>();
  for (const l of lines) bySeller.set(l.product.sellerSlug, [...(bySeller.get(l.product.sellerSlug) ?? []), l]);
  // One delivery fee per order: it is counted on the first parcel only.
  return [...bySeller.entries()].map(([sellerSlug, ls], i) => ({
    sellerSlug,
    lines: ls,
    subtotal: ls.reduce((s, l) => s + l.product.price * l.item.qty, 0),
    delivery: i === 0 ? feeFor(zoneOrDistrict) : 0,
  }));
}

export interface Totals {
  items: number;
  delivery: number;
  discount: number;
  total: number;
  parcels: number;
}

export const vouchers: Voucher[] = [
  { code: "FREEDEL", kind: "free-delivery", description: "Free delivery" },
  { code: "FREYA100", kind: "flat", amount: 100, description: "৳100 off your order" },
];

export type VoucherResult = { ok: true; voucher: Voucher; message: string } | { ok: false; message: string };

export function checkVoucher(code: string, itemsSubtotal: number): VoucherResult {
  const v = vouchers.find((x) => x.code === code.trim().toUpperCase());
  if (!v) return { ok: false, message: "That voucher code isn't valid." };
  if (v.kind === "free-delivery" && FREE_DELIVERY_THRESHOLD !== null && itemsSubtotal < FREE_DELIVERY_THRESHOLD) {
    return { ok: false, message: "Your order is below the minimum for free delivery." };
  }
  return { ok: true, voucher: v, message: v.kind === "free-delivery" ? "Free delivery applied." : `${v.description} applied.` };
}

export function totals(parcels: Parcel[], voucher?: Voucher): Totals {
  const items = parcels.reduce((s, p) => s + p.subtotal, 0);
  const delivery = parcels.reduce((s, p) => s + p.delivery, 0);
  let discount = 0;
  if (voucher?.kind === "flat") discount = Math.min(voucher.amount ?? 0, items);
  if (voucher?.kind === "free-delivery") discount = delivery;
  // Reaching the free-delivery target waives the fee, on top of a flat voucher.
  else if (FREE_DELIVERY_AT !== null && items >= FREE_DELIVERY_AT && delivery > 0) discount += delivery;
  return { items, delivery, discount, total: items + delivery - discount, parcels: parcels.length };
}

/** FT-YYMMDD-NNNN */
export function makeOrderId(date: Date, seq: number): string {
  const p = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", year: "2-digit", month: "2-digit", day: "2-digit" }).formatToParts(date);
  const g = (t: string) => p.find((x) => x.type === t)?.value ?? "00";
  return `FT-${g("year")}${g("month")}${g("day")}-${String(seq).padStart(4, "0")}`;
}

/** Bangladesh mobile number: 01[3-9]XXXXXXXX */
export const BD_PHONE = /^01[3-9]\d{8}$/;
