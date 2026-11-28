/**
 * Data layer contract. UI components must call ONLY these functions, never import /mock directly.
 *
 * With an API (NEXT_PUBLIC_API_URL) everything comes from it: when it cannot be reached the page gets
 * nothing (and the production server throws), never made-up data. The files in /mock are used only by
 * a site built without any API. Still built in, because the backend has nothing for them: the text of
 * the landing pages and the scripted answers of the assistant.
 */
import categoriesJson from "@/mock/categories.json";
import sellersJson from "@/mock/sellers.json";
import bannersJson from "@/mock/banners.json";
import { products as allProducts } from "@/mock/products";
import { photo } from "@/lib/photos";
import { districts } from "@/mock/districts";
import { ApiError, apiEnabled } from "./client";
import { orFallback } from "./fallback";
import { getSiteInfo } from "./site-info";
import { fillCompany } from "@/lib/company";
import { listOrders } from "./orders";
import { fetchDistricts } from "./locations";
import { fetchSellerPlans, fetchShopCards, fetchCategories, fetchFooterPage, fetchHome, fetchPopular, fetchProduct, fetchProducts, fetchProductsByIds, fetchSlugs, fetchSuggestions, isApiId } from "./catalog";
import { landingPages } from "@/mock/content";
import { emptyReviews, fetchProductReviews, fetchQuestions, type ProductQuestion, type ReviewPage } from "./engagement";
import type { PlanContent } from "@/components/info/plan-types";
import type { AssistantReply, Banner, Category, District, FlashSale, LandingPage, Order, Product, Seller } from "@/types";

/** Medicines live in /medicine: they stay out of the general shop lists, best sellers and header search. */
const shopProducts = allProducts.filter((p) => p.categorySlug !== "medicine");
const categories = (categoriesJson as Category[]).map((c) => ({ ...c, image: photo(`/images/categories/${c.slug}.jpg`) }));
const sellers = (sellersJson as Seller[]).map((s) => ({ ...s, image: photo(`/images/sellers/${s.slug}.jpg`) }));
const banners = (bannersJson as Banner[]).map((b, i) => ({ ...b, image: photo(`/images/banners/hero-${i + 1}.jpg`) }));

const delay = (ms = 120) => new Promise<void>((r) => setTimeout(r, ms));
const none = async <T,>(value: T) => value;

export interface HomeData {
  banners: Banner[];
  categories: Category[];
  flashSale: FlashSale;
  flashProducts: Product[];
  bestSellers: Product[];
}

async function mockGetCategories(): Promise<Category[]> {
  return categories;
}

/** Open shops from the API (a demo shop without a picture of its own gets the site's picture file). */
export async function getSellers(): Promise<Seller[]> {
  if (!apiEnabled) return sellers;
  try {
    return (await fetchShopCards()).map((s) => ({ ...s, image: s.image ?? photo(`/images/sellers/${s.slug}.jpg`) }));
  } catch (error) {
    return orFallback("getSellers", error, () => []);
  }
}

export async function getSeller(slug: string): Promise<Seller | null> {
  return (await getSellers()).find((s) => s.slug === slug) ?? null;
}

export interface ProductQuery {
  filters?: {
    category?: string;
    q?: string;
    minPrice?: number;
    maxPrice?: number;
    minRating?: number;
    returnDays?: 7 | 3;
    seller?: string;
    flash?: boolean;
  };
  sort?: "recommended" | "best" | "price-asc" | "price-desc" | "newest" | "rating";
  page?: number;
  pageSize?: number;
}

export interface ProductPage {
  items: Product[];
  total: number;
  page: number;
  pageSize: number;
}

async function mockGetProducts({ filters = {}, sort = "best", page = 1, pageSize = 10 }: ProductQuery = {}): Promise<ProductPage> {
  const q = filters.q?.trim().toLowerCase();
  let list = (filters.category === "medicine" ? allProducts : shopProducts).filter(
    (p) =>
      (!filters.category || p.categorySlug === filters.category) &&
      (!q || p.title.toLowerCase().includes(q)) &&
      (filters.minPrice === undefined || p.price >= filters.minPrice) &&
      (filters.maxPrice === undefined || p.price <= filters.maxPrice) &&
      (filters.minRating === undefined || p.rating >= filters.minRating) &&
      (!filters.returnDays || p.returnDays === filters.returnDays) &&
      (!filters.seller || p.sellerSlug === filters.seller) &&
      (!filters.flash || Boolean(p.flash)),
  );
  const score = (p: Product) => p.rating * Math.log10(p.reviewCount + 10);
  const sorters: Record<NonNullable<ProductQuery["sort"]>, (a: Product, b: Product) => number> = {
    recommended: (a, b) => score(b) - score(a),
    best: (a, b) => b.reviewCount - a.reviewCount,
    "price-asc": (a, b) => a.price - b.price,
    "price-desc": (a, b) => b.price - a.price,
    newest: (a, b) => b.createdAt.localeCompare(a.createdAt),
    rating: (a, b) => b.rating - a.rating,
  };
  list = [...list].sort(sorters[sort]);
  const start = (page - 1) * pageSize;
  return { items: list.slice(start, start + pageSize), total: list.length, page, pageSize };
}

async function mockSearchProducts(q: string): Promise<Product[]> {
  const term = q.trim().toLowerCase();
  if (!term) return [];
  return shopProducts.filter((p) => p.title.toLowerCase().includes(term)).slice(0, 6);
}

async function mockGetProduct(slug: string): Promise<Product | null> {
  return allProducts.find((p) => p.slug === slug) ?? null;
}

async function mockGetProductsByIds(ids: string[]): Promise<Product[]> {
  return ids.map((id) => allProducts.find((p) => p.id === id)).filter((p): p is Product => Boolean(p));
}

/** "You may also like" under the cart: same categories as what is in the cart first, then the best sellers. */
async function mockGetCartRecommendations(cartProductIds: string[], limit = 8): Promise<Product[]> {
  const inCart = new Set(cartProductIds);
  const cats = new Set(allProducts.filter((p) => inCart.has(p.id)).map((p) => p.categorySlug));
  const pool = allProducts.filter((p) => !inCart.has(p.id) && p.images && p.images.length > 0);
  const byRelevance = (p: Product) => (cats.has(p.categorySlug) ? 1 : 0);
  return [...pool].sort((a, b) => byRelevance(b) - byRelevance(a) || b.reviewCount - a.reviewCount).slice(0, limit);
}

async function mockGetHomeData(): Promise<HomeData> {
  const flashProducts = shopProducts.filter((p) => p.flash).slice(0, 6);
  return {
    banners,
    categories,
    // Ends in 02:12:25 from the moment the page is rendered (mock anchor).
    flashSale: {
      endsAt: new Date(Date.now() + (2 * 3600 + 12 * 60 + 25) * 1000).toISOString(),
      productIds: flashProducts.map((p) => p.id),
      upToPercent: 40,
    },
    flashProducts,
    bestSellers: [...shopProducts].sort((a, b) => b.reviewCount - a.reviewCount),
  };
}

/* ------------------------------------------------------------------ */
/* Reviews, questions, geography, delivery, vouchers                   */
/* ------------------------------------------------------------------ */

/** Real reviews only: demo products have none. A product the shop counts no review for is not asked
 * about (hundreds of pages are built at once). */
export async function getReviews(productId: string, count?: number): Promise<ReviewPage> {
  if (!apiEnabled || !isApiId(productId) || count === 0) return emptyReviews();
  try {
    return await fetchProductReviews(productId);
  } catch (error) {
    return orFallback("getReviews", error, emptyReviews);
  }
}

export async function getQuestions(productId: string): Promise<ProductQuestion[]> {
  if (!apiEnabled || !isApiId(productId)) return [];
  try {
    return (await fetchQuestions(productId)).items;
  } catch (error) {
    return orFallback("getQuestions", error, () => []);
  }
}

export async function getDistricts(): Promise<District[]> {
  if (!apiEnabled) return districts;
  try {
    return await fetchDistricts();
  } catch (error) {
    return orFallback("getDistricts", error, () => []);
  }
}

/** The seller plans on offer, or undefined for a site without an API (the pages then show their built-in text). */
export async function getSellerPlans(): Promise<PlanContent[] | undefined> {
  if (!apiEnabled) return undefined;
  try {
    return await fetchSellerPlans();
  } catch (error) {
    return orFallback("getSellerPlans", error, () => []);
  }
}

/* ------------------------------------------------------------------ */
/* Orders (real: placing is lib/api/cart, reading is lib/api/orders)   */
/* ------------------------------------------------------------------ */

/** The logged in customer's orders, newest first (empty for a guest or when the server is away). */
export async function getMyOrders(): Promise<Order[]> {
  try {
    return await listOrders();
  } catch (error) {
    console.warn("getMyOrders: could not load the orders", error);
    return [];
  }
}

/** The text of a landing page is built in; the product it sells comes from the shop. */
export async function getLandingPage(slug: string): Promise<(LandingPage & { product: Product }) | null> {
  const page = landingPages.find((l) => l.slug === slug);
  const sample = page && allProducts.find((p) => p.id === page.productId);
  if (!page || !sample) return null;
  const product = apiEnabled ? await getProduct(sample.slug) : sample;
  return product ? { ...page, product } : null;
}

async function mockGetAllSlugs() {
  return {
    products: allProducts.map((p) => p.slug),
    categories: categories.map((c) => c.slug),
    sellers: sellers.map((s) => s.slug),
  };
}

/* ------------------------------------------------------------------ */
/* Freya AI assistant: scripted answers (there is no AI backend). The products it shows are real
   search results and it never makes up an order. */
/* ------------------------------------------------------------------ */

export async function askAssistant(message: string, image?: string): Promise<AssistantReply> {
  await delay(400);
  if (image) return { text: "I cannot search by photo yet. Type what you are looking for." };
  const q = message.toLowerCase();
  if (/order|track|where is|ft-\d/.test(q)) return { text: "Open My orders to see where your parcel is, or use Track order with your order number and phone.", orderId: "orders" };
  if (/return|refund/.test(q)) return { text: "Open My account, then Returns, pick the item and ask for the return. Refunds are paid within 10 days of an approved return." };
  const budget = /under\s*(?:৳|tk\.?)?\s*([\d,]+)/.exec(q)?.[1]?.replace(/,/g, "");
  const words = q
    .replace(/under\s*(?:৳|tk\.?)?\s*[\d,]+/, " ")
    .replace(/\b(find|show|me|i|need|want|a|an|the|please|for|my)\b/g, " ")
    .replace(/[^\p{L}\p{N}\s-]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
  if (!words && !budget) return { text: "I can find products by name and budget. Try: earbuds under ৳2,000.", chips: ["Find earbuds", "Where is my order?"] };
  const found = (await getProducts({ filters: { q: words || undefined, maxPrice: budget ? Number(budget) : undefined }, sort: "best", pageSize: 3 })).items;
  return found.length
    ? { text: "Here is what I found in the shop.", productIds: found.map((p) => p.id), compare: found.length > 1 }
    : { text: "I could not find that. Try another word or a higher budget." };
}

/* ------------------------------------------------------------------ */
/* Catalog: the real backend. The built-in data only for a site without one. */
/* ------------------------------------------------------------------ */

/** `empty` is what the browser gets when the API fails (the production server throws instead). */
async function viaApi<T>(label: string, real: () => Promise<T>, offline: () => Promise<T>, empty: () => Promise<T>): Promise<T> {
  if (!apiEnabled) return offline();
  try {
    return await real();
  } catch (error) {
    return orFallback(label, error, empty);
  }
}

export const getCategories = (): Promise<Category[]> => viaApi("getCategories", fetchCategories, mockGetCategories, () => none([]));

export const getProducts = (query: ProductQuery = {}): Promise<ProductPage> =>
  viaApi(
    "getProducts",
    () => fetchProducts({ ...query, sort: query.sort ?? "best" }),
    () => mockGetProducts(query),
    () => none({ items: [], total: 0, page: query.page ?? 1, pageSize: query.pageSize ?? 10 }),
  );

export const searchProducts = (q: string): Promise<Product[]> =>
  viaApi("searchProducts", () => (q.trim() ? fetchSuggestions(q.trim()) : Promise.resolve([])), () => mockSearchProducts(q), () => none([]));

export const getProduct = (slug: string): Promise<Product | null> => viaApi("getProduct", () => fetchProduct(slug), () => mockGetProduct(slug), () => none(null));

/** With the API only real ids exist: an old made-up id left in somebody's browser is dropped. */
export async function getProductsByIds(ids: string[]): Promise<Product[]> {
  const list = await viaApi(
    "getProductsByIds",
    () => (ids.some(isApiId) ? fetchProductsByIds(ids) : Promise.resolve([])),
    () => mockGetProductsByIds(ids),
    () => none([]),
  );
  const byId = new Map(list.map((p) => [p.id, p]));
  return ids.map((id) => byId.get(id)).filter((p): p is Product => Boolean(p));
}

export const getCartRecommendations = (cartProductIds: string[], limit = 8): Promise<Product[]> =>
  viaApi(
    "getCartRecommendations",
    async () => {
      const popular = await fetchPopular(limit + cartProductIds.length);
      return popular.filter((p) => !cartProductIds.includes(p.id)).slice(0, limit);
    },
    () => mockGetCartRecommendations(cartProductIds, limit),
    () => none([]),
  );

export const getHomeData = (): Promise<HomeData> =>
  viaApi("getHomeData", fetchHome, mockGetHomeData, () =>
    none({ banners: [], categories: [], flashSale: { endsAt: new Date().toISOString(), productIds: [], upToPercent: 0 }, flashProducts: [], bestSellers: [] }),
  );

export async function getAllSlugs() {
  if (!apiEnabled) return mockGetAllSlugs();
  try {
    const [real, shops] = await Promise.all([fetchSlugs(), fetchShopCards()]);
    return { products: real.products, categories: real.categories, sellers: shops.map((s) => s.slug) };
  } catch (error) {
    return orFallback("getAllSlugs", error, () => ({ products: [], categories: [], sellers: [] }));
  }
}

/** The text of one footer page from the backend, or the built-in text when the API is off or cannot be reached. */
export async function getFooterPage<T>(slug: string, fallback: T): Promise<T> {
  // company tokens are filled here too: the built-in text has them, and the backend's answer already is filled
  const info = await getSiteInfo();
  return fillCompany(await footerPageText(slug, fallback), info);
}

async function footerPageText<T>(slug: string, fallback: T): Promise<T> {
  if (!apiEnabled) return fallback;
  try {
    return (await fetchFooterPage<T>(slug)) ?? fallback;
  } catch (error) {
    // a page the server does not have is not a failure: its built-in text is the page
    if (error instanceof ApiError && error.status === 404) return fallback;
    return orFallback(`getFooterPage(${slug})`, error, () => fallback);
  }
}
