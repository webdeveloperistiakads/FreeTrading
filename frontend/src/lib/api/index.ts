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
import type { Banner, Category, FlashSale, Product, Seller } from "@/types";

const categories = categoriesJson as Category[];
const sellers = sellersJson as Seller[];
const banners = bannersJson as Banner[];

const delay = (ms = 120) => new Promise<void>((r) => setTimeout(r, ms));

export interface HomeData {
  banners: Banner[];
  categories: Category[];
  flashSale: FlashSale;
  flashProducts: Product[];
  bestSellers: Product[];
}

export async function getCategories(): Promise<Category[]> {
  await delay();
  return categories;
}

export async function getSellers(): Promise<Seller[]> {
  await delay();
  return sellers;
}

export async function getSeller(slug: string): Promise<Seller | null> {
  await delay();
  return sellers.find((s) => s.slug === slug) ?? null;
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
  };
  sort?: "best" | "price-asc" | "price-desc" | "newest" | "rating";
  page?: number;
  pageSize?: number;
}

export interface ProductPage {
  items: Product[];
  total: number;
  page: number;
  pageSize: number;
}

export async function getProducts({ filters = {}, sort = "best", page = 1, pageSize = 10 }: ProductQuery = {}): Promise<ProductPage> {
  await delay();
  const q = filters.q?.trim().toLowerCase();
  let list = allProducts.filter(
    (p) =>
      (!filters.category || p.categorySlug === filters.category) &&
      (!q || p.title.toLowerCase().includes(q)) &&
      (filters.minPrice === undefined || p.price >= filters.minPrice) &&
      (filters.maxPrice === undefined || p.price <= filters.maxPrice) &&
      (filters.minRating === undefined || p.rating >= filters.minRating) &&
      (!filters.returnDays || p.returnDays === filters.returnDays) &&
      (!filters.seller || p.sellerSlug === filters.seller),
  );
  const sorters: Record<NonNullable<ProductQuery["sort"]>, (a: Product, b: Product) => number> = {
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

export async function searchProducts(q: string): Promise<Product[]> {
  await delay(80);
  const term = q.trim().toLowerCase();
  if (!term) return [];
  return allProducts.filter((p) => p.title.toLowerCase().includes(term)).slice(0, 6);
}

export async function getProduct(slug: string): Promise<Product | null> {
  await delay();
  return allProducts.find((p) => p.slug === slug) ?? null;
}

export async function getProductsByIds(ids: string[]): Promise<Product[]> {
  await delay(60);
  return ids.map((id) => allProducts.find((p) => p.id === id)).filter((p): p is Product => Boolean(p));
}

export async function getHomeData(): Promise<HomeData> {
  await delay();
  const flashProducts = allProducts.filter((p) => p.flash).slice(0, 6);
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
    bestSellers: [...allProducts].sort((a, b) => b.reviewCount - a.reviewCount),
  };
}
