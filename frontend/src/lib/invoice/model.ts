import { groupSouthAsian } from "@/lib/format";
import { zoneName, type Zone } from "@/lib/pricing";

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
  paymentMethod: "Cash on delivery" | "bKash" | "Nagad";
  /** Paid (or to be paid) online: the rider collects nothing. */
  online?: boolean;
  /** The payment company's transaction id. */
  paymentReference?: string | null;
  /** VAT inside the total, when this invoice shows it (basis points). */
  vatRateBps?: number | null;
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

export const statusLabel: Record<InvoiceStatus, string> = { due: "Due on delivery", paid: "Paid", cancelled: "Cancelled" };

/** The words of an invoice that depend on how it is paid. */
export function paymentWords(inv: Pick<InvoiceDocument, "status" | "online">) {
  const paid = inv.status === "paid";
  if (!inv.online) {
    return {
      status: statusLabel[inv.status],
      amountLine: paid ? "Paid by customer" : "Collect from customer",
      term: "Please pay the rider the exact amount above. Riders never ask for extra money.",
    };
  }
  return {
    status: inv.status === "cancelled" ? statusLabel.cancelled : paid ? "Paid online" : "Awaiting payment",
    amountLine: paid ? "Paid online" : "To pay online",
    term: "This order is paid online. The rider never asks for money.",
  };
}
