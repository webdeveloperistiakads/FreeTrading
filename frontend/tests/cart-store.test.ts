import { afterEach, describe, expect, it, vi } from "vitest";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const VARIANT = "11111111-1111-4111-8111-111111111111";
const PRODUCT = "22222222-2222-4222-8222-222222222222";

const cart = (qty: number) => ({
  groups: qty
    ? [{
        seller_id: "s", seller_slug: "kettle-house", seller_name: "Kettle House", subtotal_poisha: 65000 * qty, subtotal_display: "",
        items: [{ id: "item-1", variant_id: VARIANT, product_id: PRODUCT, product_slug: "kettle", product_name: "Steel kettle", variant_name: "Standard", image_url: null, qty, unit_price_poisha: 65000, unit_price_display: "", price_at_add_poisha: 65000, line_total_poisha: 65000 * qty, line_total_display: "", available: 9, max_qty: 9, needs_prescription: false, warnings: [] }],
      }]
    : [],
  item_count: qty, subtotal_poisha: 65000 * qty, subtotal_display: "",
});

async function setup(handler: (request: Request) => Response | Promise<Response>) {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api.test");
  vi.stubGlobal("fetch", async (request: Request) => handler(request));
  const stores = await import("@/lib/stores");
  return stores;
}

describe("server cart store", { timeout: 60_000 }, () => {
  // the first import compiles the stores and the toast component, which is slow on a cold cache
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    vi.resetModules();
  });

  it("adds by real variant id and mirrors the server's lines in taka", async () => {
    const sent: unknown[] = [];
    const { useCart, lineKey } = await setup(async (r) => {
      sent.push(await r.clone().json());
      return json(cart(2));
    });
    const result = await useCart.getState().add({ productId: PRODUCT, variantId: VARIANT, qty: 2 });
    expect(result).toEqual({ ok: true });
    expect(sent[0]).toEqual({ variant_id: VARIANT, qty: 2 });
    const [line] = useCart.getState().items;
    expect(line && lineKey(line)).toBe(VARIANT);
    expect(line?.line).toMatchObject({ itemId: "item-1", price: 650, maxQty: 9, sellerSlug: "kettle-house" });
  });

  it("reports the server's message and shows what the server really has", async () => {
    const { useCart } = await setup((r) =>
      r.method === "POST" ? json({ error: { code: "out_of_stock", message: "Only 1 left in stock." } }, 409) : json(cart(1)),
    );
    const result = await useCart.getState().add({ productId: PRODUCT, variantId: VARIANT, qty: 5 });
    expect(result).toEqual({ ok: false, message: "Only 1 left in stock." });
    expect(useCart.getState().items[0]?.qty).toBe(1);
  });

  it("refuses a made-up mock id without calling the cart", async () => {
    const calls: string[] = [];
    const { useCart } = await setup((r) => {
      calls.push(`${r.method} ${new URL(r.url).pathname}`);
      return json(cart(0));
    });
    const result = await useCart.getState().add({ productId: "med-m1", qty: 1 });
    expect(result.ok).toBe(false);
    expect(calls).not.toContain("POST /api/v1/cart/items");
  });

  it("removes a line by its variant", async () => {
    const calls: string[] = [];
    const { useCart } = await setup((r) => {
      calls.push(`${r.method} ${new URL(r.url).pathname}`);
      return json(cart(r.method === "DELETE" ? 0 : 1));
    });
    await useCart.getState().load();
    await useCart.getState().remove(VARIANT);
    expect(calls).toContain("DELETE /api/v1/cart/items/item-1");
    expect(useCart.getState().items).toEqual([]);
  });
});
