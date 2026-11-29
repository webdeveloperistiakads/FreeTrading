import { afterEach, describe, expect, it, vi } from "vitest";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const err = (code: string, status: number) => json({ error: { code, message: code, details: {}, request_id: "r" } }, status);

const ID = "11111111-1111-4111-8111-111111111111";
const card = (over: Record<string, unknown> = {}) => ({
  id: ID, slug: "electric-kettle", name: "Electric kettle", category_slug: "home-kitchen", category_name: "Home & Kitchen", subcategory: null,
  seller_slug: "rannaghor-store", seller_name: "Rannaghor Store", brand: null, price_poisha: 165000, price_display: "Tk 1,650",
  compare_at_price_poisha: null, compare_at_display: null, discount_percent: 0, rating_avg: 4.7, rating_count: 233, sold_count: 10,
  return_days: 7, cod: true, tint: "mint", is_medicine: false, needs_prescription: false, in_stock: true,
  image_url: "http://localhost:3000/images/products/electric-kettle-1.jpg", image_urls: ["http://localhost:3000/images/products/electric-kettle-1.jpg", "https://cdn.example.com/x.webp"],
  flash: null, created_at: "2026-11-01T00:00:00Z", ...over,
});

async function setup(handler: (path: string, search: URLSearchParams) => Response | Promise<Response>) {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api.test");
  const calls: string[] = [];
  vi.stubGlobal("fetch", async (raw: RequestInfo | URL, init?: RequestInit) => {
    const req = raw instanceof Request ? raw : new Request(raw, init);
    const url = new URL(req.url);
    calls.push(`${url.pathname}${url.search}`);
    return handler(url.pathname, url.searchParams);
  });
  vi.resetModules();
  const lib = await import("@/lib/api");
  return { lib, calls };
}

describe("real catalog", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("maps a flash product: flash price is the price, the normal price is struck through", async () => {
    const { lib } = await setup(() =>
      json({ items: [card({ flash: { sale_price_poisha: 115000, sale_price_display: "Tk 1,150", sold: 54, left: 46, max_per_order: 3 } })], total: 1, page: 1, pages: 1, query: "" }),
    );
    const page = await lib.getProducts({ filters: { flash: false }, pageSize: 5 });
    const p = page.items[0]!;
    expect(p).toMatchObject({ id: ID, title: "Electric kettle", price: 1150, oldPrice: 1650, categorySlug: "home-kitchen", sellerSlug: "rannaghor-store", returnDays: 7, tint: "mint" });
    expect(p.flash).toEqual({ sold: 54, left: 46, maxPerOrder: 3 });
    expect(p.images).toEqual(["/images/products/electric-kettle-1.jpg", "https://cdn.example.com/x.webp"]); // the site's own files become paths
  });

  it("keeps the full address of an uploaded picture, which lives on the picture server", async () => {
    const uploaded = "https://cdn.example.com/images/0123456789abcdef0123456789abcdef-800.webp";
    const { lib } = await setup(() => json({ items: [card({ image_url: uploaded, image_urls: [uploaded] })], total: 1, page: 1, pages: 1, query: "" }));
    expect((await lib.getProducts()).items[0]!.images).toEqual([uploaded]);
  });

  it("a normal product shows compare-at as the old price", async () => {
    const { lib } = await setup(() => json({ items: [card({ compare_at_price_poisha: 215000 })], total: 1, page: 1, pages: 1, query: "" }));
    const p = (await lib.getProducts()).items[0]!;
    expect(p).toMatchObject({ price: 1650, oldPrice: 2150 });
  });

  it("sends UI filters as the API wants them (poisha, sort names, medicine stays out)", async () => {
    const { lib, calls } = await setup(() => json({ items: [], total: 0, page: 2, pages: 1, query: "kettle" }));
    await lib.getProducts({ filters: { q: "kettle", category: "electronics", minPrice: 500, maxPrice: 2000, minRating: 4, seller: "gadget-bazar", returnDays: 3 }, sort: "price-asc", page: 2, pageSize: 10 });
    const url = new URL(`http://x${calls[0]}`);
    expect(url.pathname).toBe("/api/v1/search");
    expect(Object.fromEntries(url.searchParams)).toMatchObject({ q: "kettle", category: "electronics", min_price: "50000", max_price: "200000", rating: "4", seller: "gadget-bazar", return_days: "3", is_medicine: "false", sort: "price_asc", page: "2", limit: "10" });
    await lib.getProducts({ filters: { category: "medicine" } });
    expect(new URL(`http://x${calls[1]}`).searchParams.has("is_medicine")).toBe(false);
    await lib.getProducts({ filters: { q: "kettle" }, sort: "best" });
    expect(new URL(`http://x${calls[2]}`).searchParams.get("sort")).toBe("relevance");
  });

  it("product page: detail with variants, about and specs; a missing product is null, not an error", async () => {
    const detail = {
      ...card(), description_html: "<ul><li>Fast</li></ul>", about: ["Fast", "Quiet"],
      variants: [
        { id: "v1", sku: "A", name: "Midnight black", swatch: "#15181d", price_poisha: 129000, price_display: "", compare_at_price_poisha: null, compare_at_display: null, stock_available: 5, in_stock: true, weight_grams: 0, image_url: null, flash: null },
        { id: "v2", sku: "B", name: "Pearl white", swatch: "#f3f1ec", price_poisha: 129000, price_display: "", compare_at_price_poisha: null, compare_at_display: null, stock_available: 5, in_stock: true, weight_grams: 0, image_url: "http://localhost:3000/images/products/white.jpg", flash: null },
      ],
      images: [{ id: "i1", variant_id: null, url: "http://localhost:3000/images/products/a.jpg", thumb_url: "", large_url: "", alt: "", width: null, height: null }],
      attributes: [{ name: "Bluetooth", value: "5.3" }],
      seller: {}, delivery: {},
    };
    const { lib } = await setup((path) => (path.endsWith("/missing") ? err("product_not_found", 404) : json(detail)));
    const p = (await lib.getProduct("electric-kettle"))!;
    expect(p.images).toEqual(["/images/products/a.jpg"]);
    expect(p.variants).toEqual([
      { id: "v1", label: "Midnight black", swatch: "#15181d", image: "/images/products/electric-kettle-1.jpg" },
      { id: "v2", label: "Pearl white", swatch: "#f3f1ec", image: "/images/products/white.jpg" },
    ]);
    expect(p.about).toEqual(["Fast", "Quiet"]);
    expect(p.specs).toEqual([{ label: "Bluetooth", value: "5.3" }]);
    expect(await lib.getProduct("missing")).toBeNull();
  });

  it("a single 'Standard' variant is not shown as a choice", async () => {
    const detail = { ...card(), description_html: "", about: [], variants: [{ id: "v1", sku: "A", name: "Standard", swatch: null, price_poisha: 100, price_display: "", compare_at_price_poisha: null, compare_at_display: null, stock_available: 1, in_stock: true, weight_grams: 0, image_url: null, flash: null }], images: [], attributes: [], seller: {}, delivery: {} };
    const { lib } = await setup(() => json(detail));
    expect((await lib.getProduct("x"))!.variants).toEqual([]);
  });

  it("home: banners, categories, flash sale and best sellers in one call", async () => {
    const home = {
      hero_banners: [{ id: "b1", placement: "home_hero", title: "Verified sellers. Pay when it arrives.", subtitle: "copy", link: "/search?q=", image_url: "http://localhost:3000/images/banners/hero-1.jpg", sort_order: 0, extra: { pill: "COD", headline: "Verified sellers.", accent: "Pay when it arrives.", copy: "Shop", primary_cta: { label: "Start shopping", href: "/search?q=" }, secondary_cta: { label: "How", href: "/how-cod-works" } } }],
      strip_banners: [],
      flash_sale: { id: "f", title: "Flash", starts_at: "2026-11-01T00:00:00Z", ends_at: "2026-11-05T00:00:00Z", up_to_percent: 40, products: [card()] },
      categories: [{ id: "c", parent_id: null, name: "Medicine", slug: "medicine", icon_key: "pill", image_url: null, tint: "mint", show_in_nav: true, sort_order: 1, product_count: 12, children: [{ id: "c2", name: "Capsule" }] }],
      sections: [{ id: "s", type: "best_sellers", title: "Best", products: [card({ slug: "b" })] }],
    };
    const { lib } = await setup(() => json(home));
    const data = await lib.getHomeData();
    expect(data.banners[0]).toMatchObject({ headline: "Verified sellers.", accent: "Pay when it arrives.", image: "/images/banners/hero-1.jpg", primaryCta: { href: "/search?q=" }, secondaryCta: { href: "/how-cod-works" } });
    expect(data.flashSale).toEqual({ endsAt: "2026-11-05T00:00:00Z", productIds: [ID], upToPercent: 40 });
    expect(data.categories[0]).toMatchObject({ slug: "medicine", href: "/medicine", productCount: 12, subcategories: ["Capsule"], showInNav: true });
    expect(data.bestSellers.map((p) => p.slug)).toEqual(["b"]);
  });

  it("shows nothing, never the built-in data, when the backend cannot be reached", async () => {
    vi.spyOn(console, "warn").mockImplementation(() => {});
    const { lib } = await setup(() => {
      throw new TypeError("connection refused");
    });
    expect(await lib.getCategories()).toEqual([]);
    expect((await lib.getHomeData()).flashProducts).toEqual([]);
    expect(await lib.getProduct("electric-kettle-1-8l-steel")).toBeNull();
    expect((await lib.getAllSlugs()).products).toEqual([]);
    expect(await lib.searchProducts("kettle")).toEqual([]);
    expect(await lib.getSellers()).toEqual([]);
    expect(await lib.getSellerPlans()).toEqual([]);
    // the text of a page is not shop data: the built-in words stay
    expect((await lib.getFooterPage("help", { fallback: true })).fallback).toBe(true);
  });

  it("made-up ids left in a browser are dropped, only real ids are asked for", async () => {
    const { lib, calls } = await setup(() => json({ items: [card()], next_cursor: null }));
    const items = await lib.getProductsByIds(["med-m2", ID, "unknown"]);
    expect(items.map((p) => p.id)).toEqual([ID]);
    expect(calls[0]).toContain(`ids=${ID}`);
    expect(calls[0]).not.toContain("med-m2");
  });

  it("the assistant never makes up an order", async () => {
    const { lib, calls } = await setup(() => json({}));
    const reply = await lib.askAssistant("Where is my order FT-261109-0042?");
    expect(reply.text).not.toMatch(/Pathao|৳|FT-/);
    expect(calls).toEqual([]);
  });

  it("footer pages come from the backend when it has them", async () => {
    const { lib } = await setup((path) => (path.includes("/pages/") ? json({ slug: "help", title: "Help", body: { meta: { title: "From the API" } }, updated_at: "" }) : json({})));
    const page = await lib.getFooterPage<{ meta: { title: string } }>("help", { meta: { title: "built-in" } });
    expect(page.meta.title).toBe("From the API");
  });

  it("the API can be switched off: only the mock is used", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "");
    vi.stubGlobal("fetch", () => {
      throw new Error("no network calls expected");
    });
    vi.resetModules();
    const lib = await import("@/lib/api");
    expect((await lib.getCategories()).length).toBeGreaterThan(5);
    expect((await lib.getFooterPage("x", 5))).toBe(5);
  });
});
