// Mirrors doc/api.md. Field names are the API's, so they stay snake_case.

export type Locale = 'en' | 'bn';
export type SellerTier = 'official' | 'verified';
export type ZoneCode = 'dhaka_inside' | 'dhaka_suburb' | 'outside_dhaka';

export interface ApiEnvelope<T, M = Record<string, unknown>> {
  data: T;
  meta: M;
  links?: { next: string | null; prev: string | null };
}

export interface PaginationMeta {
  current_page: number;
  per_page: number;
  total: number;
  last_page: number;
}

export interface ApiErrorBody {
  error: { code: string; message: string; fields?: Record<string, string[]> };
}

export interface ProductSummary {
  id: number;
  slug: string;
  title: string;
  image: { sm: string; md: string; blur: string };
  price: number;
  compare_price: number | null;
  discount_percent: number | null;
  rating: { average: number; count: number };
  sold_count: number;
  in_stock: boolean;
  store: { slug: string; name: string; tier: SellerTier };
  campaign: { slug: string; stock_cap: number; sold: number; ends_at: string } | null;
  delivery: { fee_amount: number; eta_text: string };
}

export interface Banner {
  id: number;
  image_path: string;
  image_mobile_path: string;
  link: string;
  alt: string;
}

export interface StoreSummary {
  slug: string;
  name: string;
  tier: SellerTier;
  logo: string | null;
  products_count: number;
}

export interface BrandSummary {
  slug: string;
  name: string;
}

export interface CategoryTile {
  slug: string;
  name: string;
  icon: string;
}

export interface Faq {
  id: number;
  question: string;
  answer: string;
}

interface SectionBase {
  id: number;
  title: string | null;
  subtitle: string | null;
}

export interface HeroSectionData extends SectionBase {
  type: 'hero';
  config: { autoplay_ms: number };
  banners: Banner[];
}

export interface BannerRowSectionData extends SectionBase {
  type: 'banner_row';
  config: Record<string, never>;
  banners: Banner[];
}

export interface FlashSaleSectionData extends SectionBase {
  type: 'flash_sale';
  config: { campaign_slug: string; ends_at: string };
  products: ProductSummary[];
}

export interface ProductRailSectionData extends SectionBase {
  type: 'product_rail';
  config: { layout: 'rail' | 'grid'; source: 'newest' | 'recommended'; per_page: number };
  products: ProductSummary[];
  pagination: PaginationMeta;
}

export interface TabbedRailSectionData extends SectionBase {
  type: 'tabbed_rail';
  config: Record<string, never>;
  // Only the first tab carries products; the rest load from /categories/{category_slug}/products.
  tabs: { key: string; label: string; category_slug: string | null; products: ProductSummary[] }[];
}

export interface StoreRailSectionData extends SectionBase {
  type: 'store_rail';
  config: Record<string, never>;
  stores: StoreSummary[];
}

export interface BrandRailSectionData extends SectionBase {
  type: 'brand_rail';
  config: Record<string, never>;
  brands: BrandSummary[];
}

export interface FaqSectionData extends SectionBase {
  type: 'faq';
  config: Record<string, never>;
  faqs: Faq[];
}

// `html` is the CMS escape hatch in database.md §9. `config.block` picks a built-in block so the
// three homepage blocks that have no section type of their own stay reorderable by admins.
export interface HtmlSectionData extends SectionBase {
  type: 'html';
  config: { block: 'category_shortcuts' | 'seller_cta' | 'seo_text' };
  categories?: CategoryTile[];
}

export type HomeSection =
  | HeroSectionData
  | BannerRowSectionData
  | FlashSaleSectionData
  | ProductRailSectionData
  | TabbedRailSectionData
  | StoreRailSectionData
  | BrandRailSectionData
  | FaqSectionData
  | HtmlSectionData;

export interface MenuNode {
  slug: string;
  name: string;
  children: { slug: string; name: string }[];
}

export interface Zone {
  code: ZoneCode;
  name: string;
  fee_amount: number;
  eta_text: string;
}

export interface PublicSettings {
  site_name: string;
  hotline: string;
  support_email: string;
  social_links: { facebook: string | null; youtube: string | null };
  features: { wishlist: boolean; points: boolean };
}

