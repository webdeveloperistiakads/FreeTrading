"use client";

/**
 * Mock orders and invoices store (Phase 1): Zustand + localStorage behind a small async "service" API, so the real backend
 * can replace the functions at the bottom without touching any UI. Orders themselves are written by lib/api (placeOrder).
 */
import { create } from "zustand";
import { persist } from "zustand/middleware";
import { getProductsByIds, getSellers, placeOrder, type PlaceOrderPayload } from "@/lib/api";
import { splitParcels, totals, zoneOfDistrict, type Zone } from "@/lib/pricing";
import { buildInvoice, type InvoiceDocument } from "@/lib/invoice/model";
import type { Order } from "@/types";

/** The invoice number sequence starts after this value (the next invoice is INV-YYYY-004218). */
const FIRST_COUNTER = 4217;

interface InvoiceState {
  invoices: InvoiceDocument[];
  counter: number;
  add: (invoice: InvoiceDocument) => void;
}

export const useInvoices = create<InvoiceState>()(
  persist(
    (set) => ({
      invoices: [],
      counter: FIRST_COUNTER,
      add: (invoice) => set((s) => ({ invoices: [invoice, ...s.invoices], counter: s.counter + 1 })),
    }),
    { name: "ft-invoices" },
  ),
);

const invoiceNumber = (now: Date, counter: number) =>
  `INV-${new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", year: "numeric" }).format(now)}-${String(counter + 1).padStart(6, "0")}`;

export interface CheckoutExtras {
  addressType?: "home" | "office";
  /** The order has prescription medicine and the prescription was uploaded. */
  prescription?: boolean;
}

/**
 * Places the order (lib/api) and saves its invoice. Returns both. The invoice total always equals what the rider collects.
 */
export async function placeOrderWithInvoice(payload: PlaceOrderPayload, extras: CheckoutExtras = {}): Promise<{ orders: Order[]; invoice: InvoiceDocument }> {
  const orders = await placeOrder(payload);
  const [sellers, products] = await Promise.all([getSellers(), getProductsByIds(payload.lines.map((l) => l.productId))]);
  const zone: Zone = payload.zone ?? zoneOfDistrict(payload.district);
  const lines = payload.lines.flatMap((item) => {
    const base = products.find((p) => p.id === item.productId);
    if (!base) return [];
    const price = payload.priceOverrides?.[base.id] ?? base.price;
    return [{ product: { ...base, price }, qty: item.qty, price, variantLabel: base.variants?.find((v) => v.id === item.variantId)?.label }];
  });
  const parcels = splitParcels(lines.map((l) => ({ item: { productId: l.product.id, qty: l.qty }, product: l.product })), zone);
  const sum = totals(parcels);
  const collected = orders.reduce((s, o) => s + o.codAmount, 0);
  const now = new Date();
  const state = useInvoices.getState();
  const invoice = buildInvoice({
    invoiceNo: invoiceNumber(now, state.counter),
    now,
    orderIds: orders.map((o) => o.id),
    customer: { name: payload.name, phone: payload.phone, address: payload.address, area: payload.area, district: payload.district, addressType: extras.addressType },
    zone,
    lines,
    sellers,
    parcels: parcels.length,
    delivery: sum.delivery,
    extraDiscount: Math.max(0, sum.items + sum.delivery - collected),
    prescription: extras.prescription,
  });
  state.add(invoice);
  return { orders, invoice };
}

/* ---------------------------------------------------------------- service API (replace with real endpoints in Phase 2) */

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function getOrderById(orderId: string): Promise<Order | null> {
  await wait(40);
  try {
    const all = JSON.parse(localStorage.getItem("ft-orders") ?? "[]") as Order[];
    return all.find((o) => o.id === orderId) ?? null;
  } catch {
    return null;
  }
}

export async function getInvoiceByOrderId(orderId: string): Promise<InvoiceDocument | null> {
  await wait(40);
  return useInvoices.getState().invoices.find((i) => i.orderIds.includes(orderId)) ?? null;
}

export async function getInvoiceByNumber(invoiceNo: string): Promise<InvoiceDocument | null> {
  await wait(40);
  return useInvoices.getState().invoices.find((i) => i.invoiceNo === invoiceNo) ?? null;
}

export async function listInvoices(): Promise<InvoiceDocument[]> {
  await wait(40);
  return useInvoices.getState().invoices;
}
