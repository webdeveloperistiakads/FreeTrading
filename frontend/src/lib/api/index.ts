/**
 * Data layer contract. UI components must call ONLY these functions, never import /mock directly.
 * TODO(Phase 3): replace the bodies with real HTTP calls; keep the signatures.
 * More functions (getReviews, getDeliveryQuote, applyVoucher, placeOrder, trackOrder, ...) are added
 * as their pages are built.
 */
import categoriesJson from "@/mock/categories.json";
import sellersJson from "@/mock/sellers.json";
import bannersJson from "@/mock/banners.json";
import { products as allProducts } from "@/mock/products";
import { photo } from "@/mock/photos";
import { districts } from "@/mock/districts";
import { ApiError, apiEnabled } from "./client";
import { orFallback } from "./fallback";
import { listOrders } from "./orders";
import { fetchDistricts } from "./locations";
import { fetchShopCards, fetchCategories, fetchFooterPage, fetchHome, fetchPopular, fetchProduct, fetchProducts, fetchProductsByIds, fetchSlugs, fetchSuggestions, isApiId } from "./catalog";
import { landingPages } from "@/mock/content";
import { emptyReviews, fetchProductReviews, fetchQuestions, type ProductQuestion, type ReviewPage } from "./engagement";
import { checkVoucher, deliveryFee, etaLabel, etaRange, type VoucherResult } from "@/lib/pricing";
import type { AssistantReply, Banner, Category, District, FlashSale, LandingPage, Order, Product, Seller } from "@/types";

/** Medicines live in /medicine: they stay out of the general shop lists, best sellers and header search. */
const shopProducts = allProducts.filter((p) => p.categorySlug !== "medicine");
const categories = (categoriesJson as Category[]).map((c) => ({ ...c, image: photo(`/images/categories/${c.slug}.jpg`) }));
const sellers = (sellersJson as Seller[]).map((s) => ({ ...s, image: photo(`/images/sellers/${s.slug}.jpg`) }));
const banners = (bannersJson as Banner[]).map((b, i) => ({ ...b, image: photo(`/images/banners/hero-${i + 1}.jpg`) }));

const delay = (ms = 120) => new Promise<void>((r) => setTimeout(r, ms));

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

/** Open shops from the API. The built-in cards are only used when the API cannot be reached (and
 * lend their pictures to demo shops that have none). */
export async function getSellers(): Promise<Seller[]> {
  if (!apiEnabled) return sellers;
  try {
    const pictures = new Map(sellers.map((s) => [s.slug, s.image]));
    return (await fetchShopCards()).map((s) => ({ ...s, image: s.image ?? pictures.get(s.slug) }));
  } catch (error) {
    return orFallback("getSellers", error, () => sellers);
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
  if (apiEnabled) {
    try {
      return await fetchDistricts();
    } catch (error) {
      return orFallback("getDistricts", error, () => districts);
    }
  }
  return districts;
}

export interface DeliveryQuote {
  perParcel: number;
  parcels: number;
  total: number;
  eta: string;
  etaDates: string;
}

export async function getDeliveryQuote(district: string, sellerIds: string[]): Promise<DeliveryQuote> {
  const parcels = new Set(sellerIds).size || 1;
  const perParcel = deliveryFee(district);
  return { perParcel, parcels, total: perParcel * parcels, eta: etaLabel(district), etaDates: etaRange(district) };
}

export async function applyVoucher(code: string, itemsSubtotal: number): Promise<VoucherResult> {
  await delay(250);
  return checkVoucher(code, itemsSubtotal);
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

export async function getLandingPage(slug: string): Promise<(LandingPage & { product: Product }) | null> {
  const page = landingPages.find((l) => l.slug === slug);
  const product = page && allProducts.find((p) => p.id === page.productId);
  return page && product ? { ...page, product } : null;
}

async function mockGetAllSlugs() {
  return {
    products: allProducts.map((p) => p.slug),
    categories: categories.map((c) => c.slug),
    sellers: sellers.map((s) => s.slug),
  };
}

/* ------------------------------------------------------------------ */
/* Freya AI assistant (scripted). TODO(Phase 3): call the real AI backend with the same signature. */
/* ------------------------------------------------------------------ */

export async function askAssistant(message: string, image?: string): Promise<AssistantReply> {
  await delay(900);
  const q = message.toLowerCase();
  const pick = (re: RegExp, max = 3) => allProducts.filter((p) => re.test(p.title.toLowerCase())).slice(0, max).map((p) => p.id);

  if (image) {
    return { text: "I found 3 matches for your photo. The first one has noise cancelling and a 30-hour battery.", productIds: pick(/earbuds|headphone|earphone/), chips: ["Show comparison"] };
  }
  if (/order|track|where is|ft-\d/.test(q)) {
    const m = /ft-\d{6}-\d{4}/i.exec(message);
    return { text: "Your order is with the Pathao rider and arriving today. Pay the rider ৳1,350 in cash.", orderId: (m?.[0] ?? "FT-261109-0042").toUpperCase() };
  }
  const budget = /under\s*৳?\s*([\d,]+)/.exec(q)?.[1]?.replace(/,/g, "");
  if (/earbud|headphone|earphone/.test(q)) {
    let ids = pick(/earbuds|headphone|earphone|neckband/, 5);
    if (budget) ids = allProducts.filter((p) => ids.includes(p.id) && p.price <= Number(budget)).map((p) => p.id);
    return {
      text: ids.length ? "I found earbuds in your budget. The first one has noise cancelling." : "I could not find earbuds in that budget. Try a higher amount.",
      productIds: ids.slice(0, 3),
      compare: ids.length > 1,
      chips: ["Show comparison"],
    };
  }
  if (/rice cooker/.test(q)) return { text: "Here is the rice cooker we have. The 1.8 L model keeps rice warm.", productIds: pick(/rice cooker/) };
  if (/gift|eid|mother/.test(q)) return { text: "Here are gift ideas your mother may like.", productIds: pick(/three-piece|bedsheet|serum|kettle/, 3) };
  if (/return|refund/.test(q)) return { text: "Open My orders, pick the order and tap Request return. Refunds are paid within 10 days of an approved return." };
  if (budget) return { text: `Here are popular picks under ৳${budget}.`, productIds: allProducts.filter((p) => p.price <= Number(budget)).slice(0, 3).map((p) => p.id) };
  return { text: "I can find products, compare them, or check an order. Try: earbuds under ৳2,000, or Where is my order?", chips: ["Find earbuds", "Where is my order?"] };
}

/* ------------------------------------------------------------------ */
/* Catalog: the real backend when it is on, the mock data when it is off or cannot be reached */
/* ------------------------------------------------------------------ */

async function viaApi<T>(label: string, real: () => Promise<T>, mock: () => Promise<T>): Promise<T> {
  if (!apiEnabled) return mock();
  try {
    return await real();
  } catch (error) {
    return orFallback(label, error, mock);
  }
}

export const getCategories = (): Promise<Category[]> => viaApi("getCategories", fetchCategories, mockGetCategories);

export const getProducts = (query: ProductQuery = {}): Promise<ProductPage> =>
  viaApi("getProducts", () => fetchProducts({ ...query, sort: query.sort ?? "best" }), () => mockGetProducts(query));

export const searchProducts = (q: string): Promise<Product[]> =>
  viaApi("searchProducts", () => (q.trim() ? fetchSuggestions(q.trim()) : Promise.resolve([])), () => mockSearchProducts(q));

export const getProduct = (slug: string): Promise<Product | null> => viaApi("getProduct", () => fetchProduct(slug), () => mockGetProduct(slug));

export async function getProductsByIds(ids: string[]): Promise<Product[]> {
  // Old ids from the mock data ("med-m2") and real ids (UUIDs) can both be in someone's cart or wishlist.
  const [old, real] = await Promise.all([
    mockGetProductsByIds(ids.filter((id) => !isApiId(id))),
    apiEnabled && ids.some(isApiId) ? viaApi("getProductsByIds", () => fetchProductsByIds(ids), async () => []) : Promise.resolve([]),
  ]);
  const byId = new Map([...old, ...real].map((p) => [p.id, p]));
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
  );

export const getHomeData = (): Promise<HomeData> => viaApi("getHomeData", fetchHome, mockGetHomeData);

export async function getAllSlugs() {
  const mock = await mockGetAllSlugs();
  if (!apiEnabled) return mock;
  try {
    const real = await fetchSlugs();
    return { products: real.products, categories: real.categories, sellers: mock.sellers };
  } catch (error) {
    return orFallback("getAllSlugs", error, () => mock);
  }
}

/** The text of one footer page from the backend, or the built-in text when the API is off or cannot be reached. */
export async function getFooterPage<T>(slug: string, fallback: T): Promise<T> {
  if (!apiEnabled) return fallback;
  try {
    return (await fetchFooterPage<T>(slug)) ?? fallback;
  } catch (error) {
    // a page the server does not have is not a failure: its built-in text is the page
    if (error instanceof ApiError && error.status === 404) return fallback;
    return orFallback(`getFooterPage(${slug})`, error, () => fallback);
  }
}
