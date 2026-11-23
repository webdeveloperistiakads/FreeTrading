import { groupSouthAsian } from "@/lib/format";
import { etaRange, zoneName, type Zone } from "@/lib/pricing";
import type { Product, Seller } from "@/types";

export type InvoiceStatus = "due" | "paid" | "cancelled";

export interface InvoiceItem {
  sku: string;
  title: string;
  variant: string;
  returnDays: number;
  qty: number;
  /** List price per unit (before the product discount). */
  unitPrice: number;
  /** Product discount for the whole line. */
  discount: number;
  /** What the customer pays for the line. */
  amount: number;
  /** Photo for the account list thumbnails. */
  image?: string;
}

/**
 * The one invoice data model. The on-screen invoice, the print view and the PDF all render this, so they cannot disagree.
 * It is also what the backend will return later (Phase 2): nothing in the UI depends on how it is stored.
 */
export interface InvoiceDocument {
  invoiceNo: string; // INV-2026-004218
  issuedAt: string; // ISO
  orderNo: string; // the first order of the checkout
  orderIds: string[];
  status: InvoiceStatus;
  customer: { name: string; phone: string; address: string; area: string; district: string; addressType?: "home" | "office" };
  zone: Zone;
  seller: { name: string; kyc: boolean; sellerId: string; area: string; courier: string; parcels: number; moreSellers: number };
  items: InvoiceItem[];
  subtotal: number; // list prices
  discount: number; // product discounts + voucher
  delivery: number;
  total: number; // subtotal - discount + delivery
  estDelivery: string; // "24–26 Nov 2026"
  paymentMethod: "Cash on delivery";
  /** Prescription medicine in the order: the prescription was uploaded and is checked by a pharmacist. */
  prescription?: boolean;
}

/** ৳1,150.00 (always two decimals). */
export const fmtTk = (n: number) => `${n < 0 ? "−" : ""}৳${groupSouthAsian(Math.abs(n))}${Number.isInteger(n) ? ".00" : ""}`;
/** The number part only: 1,150.00 */
export const fmtNum = (n: number) => `${groupSouthAsian(Math.abs(n))}${Number.isInteger(n) ? ".00" : ""}`;

/** 01712345678 -> +880 1712 345 678 */
export function formatPhone(phone: string): string {
  const n = phone.replace(/\D/g, "").replace(/^880/, "").replace(/^0/, "");
  return `+880 ${n.slice(0, 4)} ${n.slice(4, 7)} ${n.slice(7)}`.trim();
}

export const zoneLabel = zoneName;

export function invoiceDateLabel(iso: string): string {
  const p = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", day: "2-digit", month: "short", year: "numeric" }).format(new Date(iso));
  return p;
}

const hash = (s: string) => [...s].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
const COURIERS = ["Pathao", "Steadfast", "RedX"] as const;

export interface BuildLine {
  product: Product;
  qty: number;
  /** The price actually charged (a landing-page offer can differ from the list price). */
  price: number;
  variantLabel?: string;
}

export function buildInvoice(input: {
  invoiceNo: string;
  now: Date;
  orderIds: string[];
  customer: InvoiceDocument["customer"];
  zone: Zone;
  lines: BuildLine[];
  sellers: Seller[];
  parcels: number;
  delivery: number;
  /** Voucher or free-delivery discount on top of the product discounts. */
  extraDiscount: number;
  status?: InvoiceStatus;
  prescription?: boolean;
}): InvoiceDocument {
  const items: InvoiceItem[] = input.lines.map(({ product, qty, price, variantLabel }) => {
    const unit = product.oldPrice && product.oldPrice > price ? product.oldPrice : price;
    const words = product.slug.split("-").filter((w) => w.length > 1).slice(0, 3).map((w) => w.slice(0, 3).toUpperCase());
    return {
      sku: `FT-${words.join("-")}-${product.id.toUpperCase()}`,
      title: product.title,
      variant: variantLabel ?? "Standard",
      returnDays: product.returnDays,
      qty,
      unitPrice: unit,
      discount: (unit - price) * qty,
      amount: price * qty,
      image: product.images?.[0],
    };
  });
  const subtotal = items.reduce((s, i) => s + i.unitPrice * i.qty, 0);
  const productDiscount = items.reduce((s, i) => s + i.discount, 0);
  const discount = productDiscount + input.extraDiscount;
  const first = input.sellers.find((s) => s.slug === input.lines[0]?.product.sellerSlug);
  const sellerSlug = first?.slug ?? "seller";
  const distinct = new Set(input.lines.map((l) => l.product.sellerSlug)).size;
  return {
    invoiceNo: input.invoiceNo,
    issuedAt: input.now.toISOString(),
    orderNo: input.orderIds[0] ?? "",
    orderIds: input.orderIds,
    status: input.status ?? "due",
    customer: input.customer,
    zone: input.zone,
    seller: {
      name: first?.name ?? "Freya Trading seller",
      kyc: first?.verified ?? true,
      sellerId: `S-${10000 + (hash(sellerSlug) % 90000)}`,
      area: first?.district ?? "Dhaka",
      courier: COURIERS[hash(sellerSlug) % COURIERS.length] as string,
      parcels: input.parcels,
      moreSellers: Math.max(0, distinct - 1),
    },
    items,
    subtotal,
    discount,
    delivery: input.delivery,
    total: subtotal - discount + input.delivery,
    estDelivery: `${etaRange(input.zone, input.now)} ${new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", year: "numeric" }).format(input.now)}`,
    paymentMethod: "Cash on delivery",
    prescription: input.prescription,
  };
}

export const statusLabel: Record<InvoiceStatus, string> = { due: "Due on delivery", paid: "Paid", cancelled: "Cancelled" };
