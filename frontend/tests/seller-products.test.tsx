import { renderToString } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { PhotoGrid } from "@/components/forms/PhotoGrid";
import { EarningsCard, ProductForm, productSchema, productValues } from "@/components/seller/ProductForm";
import { changes, ProductsTable } from "@/components/seller/ProductViews";
import type { ProductSummary, SellerProduct } from "@/lib/api/seller";
import { countProducts, earnings, move, photoProblem, productPill } from "@/lib/seller/products";

vi.mock("next/navigation", () => ({ useRouter: () => ({}), usePathname: () => "/seller/products" }));
vi.mock("@/lib/view-transitions", () => ({ Link: (props: React.ComponentProps<"a">) => <a {...props} /> }));

const clean = (page: string) => page.replaceAll("<!-- -->", "");
const summary = (over: Partial<ProductSummary> = {}): ProductSummary => ({ id: "p1", name: "Leather wallet", slug: "wallet", category_name: "Fashion", sku: "WAL-1", status: "active", rejection_reason: null, price_poisha: 62_500, price_display: "Tk 625", stock_available: 12, variant_count: 1, image_url: null, created_at: "2026-11-01T00:00:00Z", ...over });
const product: SellerProduct = {
  ...summary(),
  category_id: "c1",
  brand_id: null,
  description: "Soft leather.",
  is_medicine: false,
  needs_prescription: false,
  return_days: 7,
  cod: true,
  tint: "sand",
  attributes: [],
  images: [],
  variants: [{ id: "v1", sku: "WAL-1", name: "Standard", price_poisha: 62_500, price_display: "Tk 625", compare_at_price_poisha: null, stock: 12, reserved: 0, available: 12, weight_grams: 500, swatch: null, is_active: true }],
};
const list = [summary(), summary({ id: "p2", stock_available: 4 }), summary({ id: "p3", status: "draft", stock_available: 0 })];

describe("products list", () => {
  it("counts the filters and names the status", () => {
    expect(countProducts(list)).toEqual({ All: 3, Active: 2, "Low stock": 1, Drafts: 1 });
    expect(list.map((p) => productPill(p)[0])).toEqual(["Live", "Low stock", "Hidden"]);
    // found with the real API: a product with nothing left said "Low stock"
    expect(productPill(summary({ stock_available: 0 }))).toEqual(["Out of stock", "danger"]);
  });

  it("shows category, SKU, price, low stock in red and a status word", () => {
    const page = clean(renderToString(<ProductsTable products={list} onOpen={() => undefined} />));
    expect(page.match(/<th scope="col"/g)).toHaveLength(5);
    expect(page).toContain("Fashion"); // category and code come with the list: no read for each product
    expect(page).toContain("WAL-1");
    expect(page).toContain('href="/seller/products/p2"');
    expect(page.match(/data-low/g)).toHaveLength(2);
    expect(page).toContain("Draft");
  });
});

describe("product form", () => {
  it("takes commission from the price, rounded half up", () => {
    expect(earnings(100_000, 1000)).toEqual({ price: 100_000, commission: 10_000, receive: 90_000 });
    expect(earnings(5, 1000).commission).toBe(1);
  });

  it("shows what the seller receives for the typed price", () => {
    const page = clean(renderToString(<EarningsCard priceText="1,250" commissionBps={800} delivery={{ inside: 6000, outside: 12000 }} />));
    expect(page).toContain("Freya commission (8%)");
    expect(page).toContain("-Tk 100");
    expect(page).toContain("Tk 1,150");
    expect(page).toContain("Paid by the customer");
    expect(page).toContain("Tk 60 in Dhaka, Tk 120 outside");
    expect(renderToString(<EarningsCard priceText="" commissionBps={800} delivery={null} />)).not.toContain("Tk");
  });

  it("has every field, both buttons and the review note", () => {
    const page = clean(renderToString(<ProductForm categories={[]} commissionBps={1000} delivery={null} shopApproved busy={false} onSave={async () => undefined} />));
    for (const label of ["Name", "Category", "SKU", "Price (Tk)", "Stock", "Description", "Photos", "Save draft", "Submit for review"]) expect(page).toContain(label);
    expect(page).toContain("New products are checked by Freya before they go live.");
    expect(page).toContain("at least 800 px wide");
  });

  it("offers Save changes for a product that is already on sale", () => {
    const page = renderToString(<ProductForm product={product} categories={[]} commissionBps={1000} delivery={null} shopApproved busy={false} onSave={async () => undefined} />);
    expect(page).toContain("Save changes");
    expect(page).not.toContain("Submit for review");
  });

  it("checks the typed values", () => {
    const good = { ...productValues(), name: "Wallet", category_id: "c1", price: "625" };
    expect(productSchema.safeParse(good).success).toBe(true);
    expect(productSchema.safeParse({ ...good, price: "free" }).success).toBe(false);
    expect(productSchema.safeParse({ ...good, stock: "-1" }).success).toBe(false);
    expect(productSchema.safeParse({ ...good, old_price: "600" }).success).toBe(false);
  });

  it("sends only what changed", () => {
    expect(changes(product, productValues(product))).toEqual({ details: {}, variant: {}, stock: null });
    expect(changes(product, { ...productValues(product), price: "700", stock: "3" })).toEqual({ details: {}, variant: { price_poisha: 70_000 }, stock: 3 });
  });

  it("refuses small photos and reorders new ones", () => {
    const file = { name: "a.jpg", type: "image/jpeg", size: 1000 };
    expect(photoProblem(file, 800)).toBeNull();
    expect(photoProblem(file, 799)).toContain("at least 800 px");
    expect(photoProblem({ ...file, type: "image/gif" }, 900)).toContain("JPG");
    expect(move(["a", "b", "c"], 2, 0)).toEqual(["c", "a", "b"]);
  });
});

describe("saved photos can be put in order (the server keeps the order, the first is the cover)", () => {
  const saved = [{ id: "a", url: "/a.jpg" }, { id: "b", url: "/b.jpg" }, { id: "c", url: "/c.jpg" }];
  const grid = (extra: Partial<React.ComponentProps<typeof PhotoGrid>> = {}) =>
    clean(renderToString(<PhotoGrid label="Photos" saved={saved} files={[]} onChange={() => undefined} check={() => null} {...extra} />));

  it("offers the arrows and the drag only when moving is possible", () => {
    const movable = grid({ onMoveSaved: () => undefined });
    expect(movable).toContain('aria-label="Move photo 2 earlier"');
    expect(movable).toContain('aria-label="Move photo 2 later"');
    expect(movable).toMatch(/aria-label="Move photo 1 earlier"[^>]*disabled/); // the cover cannot go earlier
    expect(movable).toMatch(/aria-label="Move photo 3 later"[^>]*disabled/);
    expect(movable.match(/draggable="true"/g)).toHaveLength(3);
    expect(grid()).not.toContain("Move photo");
    expect(grid({ onMoveSaved: () => undefined, saved: [saved[0]!] })).not.toContain("Move photo");
  });

  it("marks only the first as the cover, and moves one place", () => {
    expect(grid({ onMoveSaved: () => undefined }).match(/data-cover/g)).toHaveLength(1);
    const order = (list: string[], from: number, to: number) => move(list, from, to);
    expect(order(["a", "b", "c"], 2, 0)).toEqual(["c", "a", "b"]);
    expect(order(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
  });
});
