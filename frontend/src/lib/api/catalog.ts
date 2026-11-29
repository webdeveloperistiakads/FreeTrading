/**
 * Real catalog from the backend: home, categories, products, search, footer pages.
 * Every function returns the SAME shapes the UI already uses (Product, Category, Banner ...), so no page changes.
 * lib/api/index.ts calls these when the API is on.
 */
import type { PlanContent } from "@/components/info/plan-types";
import type { Banner, Category, FlashSale, Product, Seller, Tint } from "@/types";
import type { components } from "./schema";
import { api, ApiError, toApiError } from "./client";

type Card = components["schemas"]["ProductCard"];
type Detail = components["schemas"]["ProductDetail"];
type Hit = components["schemas"]["SearchHit"];
type CategoryOut = components["schemas"]["CategoryOut"];
type BannerOut = components["schemas"]["BannerOut"];

export type ProductSortUi = "recommended" | "best" | "price-asc" | "price-desc" | "newest" | "rating";

/** Product ids that came from the API (UUIDs) look different from the old mock ids ("med-m2"). */
export const isApiId = (id: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id);

/** Products seen on this page load, so code that only has an id (order placing) can still find them. */
const seen = new Map<string, Product>();
export const rememberedProduct = (id: string) => seen.get(id);

/** What the server names an uploaded picture. Those live in its storage, never in public/images. */
const UPLOADED_PICTURE = /^\/images\/[0-9a-f]{32}-\d{2,4}\.webp$/;

/** The site's own picture files (/images/...) are served by the site itself; anything else stays a full URL. */
export function toPath(url: string | null | undefined): string | undefined {
  if (!url) return undefined;
  try {
    const u = new URL(url);
    return u.pathname.startsWith("/images/") && !UPLOADED_PICTURE.test(u.pathname) ? u.pathname : url;
  } catch {
    return url;
  }
}

/** poisha -> taka (the UI works in taka). */
const taka = (poisha: number) => poisha / 100;

export function mapCard(p: Card | Hit | Detail): Product {
  const flash = "flash" in p ? p.flash : null;
  const base = taka(p.price_poisha);
  const compare = p.compare_at_price_poisha ? taka(p.compare_at_price_poisha) : undefined;
  const images = (p.image_urls ?? []).map((u) => toPath(u)).filter((u): u is string => Boolean(u));
  const product: Product = {
    id: p.id,
    slug: p.slug,
    title: p.name,
    categorySlug: p.category_slug,
    subcategory: p.subcategory ?? undefined,
    sellerSlug: p.seller_slug,
    // A flash product shows the flash price, with its normal price struck through.
    price: flash ? taka(flash.sale_price_poisha) : base,
    oldPrice: flash ? base : compare,
    rating: p.rating_avg,
    reviewCount: p.rating_count,
    questionCount: 0,
    returnDays: p.return_days === 3 ? 3 : 7,
    rx: p.needs_prescription || undefined,
    cod: p.cod,
    tint: p.tint as Tint,
    images: images.length ? images : undefined,
    flash: flash ? { sold: flash.sold, left: flash.left, maxPerOrder: flash.max_per_order } : undefined,
    defaultVariantId: p.default_variant_id ?? undefined,
    createdAt: "created_at" in p ? p.created_at : "",
  };
  seen.set(product.id, product);
  return product;
}

export function mapDetail(p: Detail): Product {
  const product = mapCard(p);
  const variants = p.variants.length > 1 || p.variants[0]?.name !== "Standard" ? p.variants : [];
  const main = product.images?.[0];
  const detail: Product = {
    ...product,
    images: p.images.map((i) => toPath(i.url)).filter((u): u is string => Boolean(u)),
    variants: variants.map((v) => ({ id: v.id, label: v.name, swatch: v.swatch ?? undefined, image: toPath(v.image_url) ?? main })),
    about: p.about.length ? p.about : undefined,
    specs: p.attributes.length ? p.attributes.map((a) => ({ label: a.name, value: a.value })) : undefined,
  };
  seen.set(detail.id, detail);
  return detail;
}

function mapCategory(c: CategoryOut): Category {
  return {
    slug: c.slug,
    name: c.name,
    tint: c.tint as Tint,
    icon: c.icon_key ?? undefined,
    image: toPath(c.image_url),
    productCount: c.product_count,
    showInNav: c.show_in_nav,
    subcategories: c.children.map((k) => k.name),
    href: c.slug === "medicine" ? "/medicine" : undefined,
  };
}

/** Unwraps an openapi-fetch answer: data, or a thrown ApiError. A 404 is returned as null. */
async function unwrap<T>(run: Promise<{ data?: T; error?: unknown; response: Response }>, notFoundIsNull = false): Promise<T | null> {
  const res = await run;
  if (res.error !== undefined || res.data === undefined) {
    if (notFoundIsNull && res.response.status === 404) return null;
    throw toApiError(res.error, res.response.status);
  }
  return res.data;
}

const need = <T>(value: T | null): T => {
  if (value === null) throw new ApiError("empty_response", "The server sent nothing.", 502);
  return value;
};

export async function fetchCategories(): Promise<Category[]> {
  return need(await unwrap(api.GET("/api/v1/categories"))).map(mapCategory);
}

export interface HomeApi {
  banners: Banner[];
  categories: Category[];
  flashSale: FlashSale;
  flashProducts: Product[];
  bestSellers: Product[];
}

export async function fetchHome(): Promise<HomeApi> {
  const home = need(await unwrap(api.GET("/api/v1/home")));
  const flash = home.flash_sale;
  const flashProducts = (flash?.products ?? []).map(mapCard);
  const best = home.sections.find((s) => s.type === "best_sellers")?.products ?? [];
  return {
    banners: home.hero_banners.map(mapBanner),
    categories: home.categories.map(mapCategory),
    flashSale: { endsAt: flash?.ends_at ?? new Date(Date.now() - 1000).toISOString(), productIds: flashProducts.map((p) => p.id), upToPercent: flash?.up_to_percent ?? 0 },
    flashProducts,
    bestSellers: best.map(mapCard),
  };
}

function mapBanner(b: BannerOut): Banner {
  const x = b.extra as {
    pill?: string; headline?: string; accent?: string; copy?: string;
    primary_cta?: { label: string; href: string }; secondary_cta?: { label: string; href: string } | null;
  };
  return {
    id: b.id,
    pill: x.pill ?? "",
    headline: x.headline ?? b.title,
    accent: x.accent ?? "",
    copy: x.copy ?? b.subtitle ?? "",
    image: toPath(b.image_url),
    primaryCta: x.primary_cta ?? { label: "Shop now", href: b.link ?? "/search?q=" },
    secondaryCta: x.secondary_cta ?? undefined,
  };
}

const SORTS = { recommended: "popular", best: "popular", "price-asc": "price_asc", "price-desc": "price_desc", newest: "newest", rating: "rating" } as const;

export interface ProductsApiQuery {
  filters?: { category?: string; q?: string; minPrice?: number; maxPrice?: number; minRating?: number; returnDays?: 7 | 3; seller?: string; flash?: boolean };
  sort?: ProductSortUi;
  page?: number;
  pageSize?: number;
}

/** Page-number lists (the UI shows "page 2 of 5") come from /search, which counts for us. */
export async function fetchProducts({ filters = {}, sort = "best", page = 1, pageSize = 10 }: ProductsApiQuery = {}) {
  if (filters.flash) {
    const home = await fetchHome();
    const list = home.flashProducts.filter((p) => !filters.category || p.categorySlug === filters.category);
    return { items: list.slice((page - 1) * pageSize, page * pageSize), total: list.length, page, pageSize };
  }
  const q = filters.q?.trim() ?? "";
  const res = need(
    await unwrap(
      api.GET("/api/v1/search", {
        params: {
          query: {
            q,
            category: filters.category,
            min_price: filters.minPrice !== undefined ? Math.round(filters.minPrice * 100) : undefined,
            max_price: filters.maxPrice !== undefined ? Math.round(filters.maxPrice * 100) : undefined,
            rating: filters.minRating,
            seller: filters.seller,
            return_days: filters.returnDays,
            // Medicine stays out of the general shop lists, like before.
            is_medicine: filters.category === "medicine" ? undefined : false,
            sort: q && (sort === "best" || sort === "recommended") ? "relevance" : SORTS[sort],
            page,
            limit: Math.min(pageSize, 100), // the API gives 100 at most
          },
        },
      }),
    ),
  );
  return { items: res.items.map(mapCard), total: res.total, page, pageSize };
}

export async function fetchSuggestions(q: string): Promise<Product[]> {
  const res = need(await unwrap(api.GET("/api/v1/search", { params: { query: { q, limit: 6, is_medicine: false } } })));
  return res.items.map(mapCard);
}

export async function fetchProduct(slug: string): Promise<Product | null> {
  const detail = await unwrap(api.GET("/api/v1/products/{slug}", { params: { path: { slug } } }), true);
  return detail ? mapDetail(detail) : null;
}

export async function fetchProductsByIds(ids: string[]): Promise<Product[]> {
  const real = ids.filter(isApiId);
  if (!real.length) return [];
  const res = need(await unwrap(api.GET("/api/v1/products", { params: { query: { ids: real, limit: Math.min(100, real.length) } } })));
  const byId = new Map(res.items.map((c) => [c.id, mapCard(c)]));
  return real.map((id) => byId.get(id)).filter((p): p is Product => Boolean(p));
}

export async function fetchPopular(limit: number): Promise<Product[]> {
  const res = need(await unwrap(api.GET("/api/v1/products", { params: { query: { sort: "popular", limit } } })));
  return res.items.map(mapCard);
}

/** Every product and category slug, for the static pages generated at build time. */
export async function fetchSlugs(): Promise<{ products: string[]; categories: string[] }> {
  const categories = await fetchCategories();
  const products: string[] = [];
  let cursor: string | undefined;
  do {
    const page = need(await unwrap(api.GET("/api/v1/products", { params: { query: { limit: 100, cursor, sort: "newest" } } })));
    products.push(...page.items.map((p) => p.slug));
    cursor = page.next_cursor ?? undefined;
  } while (cursor);
  const flat = categories.flatMap((c) => [c.slug]);
  return { products, categories: flat };
}

/** A footer page's content from the backend (GET /pages/{slug}), or null when the backend has no such page. */
export async function fetchFooterPage<T>(slug: string): Promise<T | null> {
  const page = await unwrap(api.GET("/api/v1/pages/{slug}", { params: { path: { slug } } }), true);
  return page ? (page.body as T) : null;
}

/** Every medicine in the shop (the pharmacy screens match them by slug). */
export async function fetchMedicines(): Promise<Product[]> {
  const out: Product[] = [];
  let cursor: string | undefined;
  do {
    const page = need(await unwrap(api.GET("/api/v1/products", { params: { query: { category: "medicine", limit: 100, cursor } } })));
    out.push(...page.items.map(mapCard));
    cursor = page.next_cursor ?? undefined;
  } while (cursor);
  return out;
}

/** Every category with its id, for the seller's product form ("Parent › Child"). */
export async function fetchCategoryOptions(): Promise<{ value: string; label: string; medicine: boolean }[]> {
  const out: { value: string; label: string; medicine: boolean }[] = [];
  const walk = (list: CategoryOut[], prefix: string, medicine: boolean) => {
    for (const c of list) {
      const label = prefix ? `${prefix} › ${c.name}` : c.name;
      const isMedicine = medicine || (!prefix && c.slug === "medicine");
      out.push({ value: c.id, label, medicine: isMedicine });
      walk(c.children ?? [], label, isMedicine);
    }
  };
  walk(need(await unwrap(api.GET("/api/v1/categories"))), "", false);
  return out;
}

/** Open shops as the storefront shows them. */
export async function fetchShopCards(): Promise<Seller[]> {
  const out: Seller[] = [];
  let cursor: string | undefined;
  do {
    const page = need(await unwrap(api.GET("/api/v1/sellers", { params: { query: { cursor, limit: 100 } } })));
    for (const s of page.items) {
      out.push({
        slug: s.slug,
        name: s.name,
        initials: s.initials,
        verified: s.verified,
        rating: s.rating_avg,
        positivePct: s.positive_pct,
        shipsIn48hPct: s.ships_in_48h_pct,
        returnRatePct: s.return_rate_pct,
        district: s.district ?? "",
        image: toPath(s.logo_url),
        ordersCount: s.orders_count,
      });
    }
    cursor = page.next_cursor ?? undefined;
  } while (cursor);
  return out;
}

/** The seller plans on offer, as the public plans page shows them (money in taka). */
export async function fetchSellerPlans(): Promise<PlanContent[]> {
  const plans = need(await unwrap(api.GET("/api/v1/seller-plans")));
  return plans.map((p) => ({
    id: p.id,
    name: p.name,
    monthly: p.monthly_fee_poisha / 100,
    commission: p.commission_bps / 100,
    tagline: p.features?.tagline ?? "",
    badge: p.features?.badge || undefined,
    included: p.features?.included ?? [],
    excluded: p.features?.excluded ?? [],
    button: p.monthly_fee_poisha ? `Choose ${p.name}` : "Start free",
    productLimit: p.product_limit ?? null,
  }));
}
