import { describe, expect, it } from "vitest";
import { BD_PHONE, checkVoucher, deliveryFee, makeOrderId, splitParcels, stockPercent, totals, vouchers, maxQty } from "../src/lib/pricing";
import type { Product } from "../src/types";

const p = (id: string, seller: string, price: number): Product =>
  ({ id, slug: id, title: id, categorySlug: "x", sellerSlug: seller, price, rating: 4, reviewCount: 1, questionCount: 0, returnDays: 7, cod: true, tint: "sky", createdAt: "" }) as Product;

describe("delivery", () => {
  it("is 60 inside Dhaka and 120 outside, per parcel", () => {
    expect(deliveryFee("Dhaka")).toBe(60);
    expect(deliveryFee("Chattogram")).toBe(120);
  });
});

describe("parcels", () => {
  const lines = [
    { item: { productId: "a", qty: 2 }, product: p("a", "s1", 1000) },
    { item: { productId: "b", qty: 1 }, product: p("b", "s2", 500) },
    { item: { productId: "c", qty: 1 }, product: p("c", "s1", 300) },
  ];
  it("splits by seller and totals each parcel", () => {
    const parcels = splitParcels(lines, "Dhaka");
    expect(parcels).toHaveLength(2);
    expect(parcels[0]).toMatchObject({ sellerSlug: "s1", subtotal: 2300, delivery: 60 });
  });
  it("adds one delivery fee per parcel", () => {
    expect(totals(splitParcels(lines, "Sylhet"))).toMatchObject({ items: 2800, delivery: 240, total: 3040, parcels: 2 });
  });
  it("applies vouchers", () => {
    const parcels = splitParcels(lines, "Dhaka");
    const flat = vouchers.find((v) => v.code === "FREYA100");
    const free = vouchers.find((v) => v.code === "FREEDEL");
    expect(totals(parcels, flat).total).toBe(2800 + 120 - 100);
    expect(totals(parcels, free).total).toBe(2800);
  });
});

describe("vouchers", () => {
  it("rejects unknown codes and accepts known ones case-insensitively", () => {
    expect(checkVoucher("nope", 1000).ok).toBe(false);
    expect(checkVoucher("freya100", 1000).ok).toBe(true);
  });
});

describe("flash sale", () => {
  it("stock bar is sold / (sold + left)", () => {
    expect(stockPercent(86, 14)).toBe(86);
  });
  it("limits quantity", () => {
    expect(maxQty({ flash: { sold: 86, left: 14, maxPerOrder: 3 } })).toBe(3);
    expect(maxQty({ flash: { sold: 99, left: 2, maxPerOrder: 3 } })).toBe(2);
  });
});

describe("ids and phones", () => {
  it("formats order ids", () => {
    expect(makeOrderId(new Date("2026-11-09T04:00:00Z"), 42)).toBe("FT-261109-0042");
  });
  it("validates Bangladesh mobile numbers", () => {
    expect(BD_PHONE.test("01712345678")).toBe(true);
    expect(BD_PHONE.test("01212345678")).toBe(false);
    expect(BD_PHONE.test("1712345678")).toBe(false);
  });
});
