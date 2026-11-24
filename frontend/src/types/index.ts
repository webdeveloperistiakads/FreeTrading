export type Tint = "peach" | "sky" | "mint" | "lavender" | "sand" | "pink";

export interface Category {
  slug: string;
  name: string;
  tint: Tint;
  icon?: string; // legacy, unused (categories now use photos)
  image?: string;
  productCount: number;
  showInNav?: boolean;
  /** Sub-categories shown as chips on /categories. */
  subcategories?: string[];
  /** Where the category opens, if not /c/<slug> (Medicine opens /medicine). */
  href?: string;
}

export interface Seller {
  slug: string;
  name: string;
  initials: string;
  verified: boolean;
  rating: number;
  positivePct: number;
  shipsIn48hPct: number;
  returnRatePct: number;
  district: string;
  image?: string;
}

export interface Variant {
  id: string;
  label: string; // e.g. "Midnight black"
  swatch?: string; // CSS colour for the swatch dot
  image?: string;
}

export interface Product {
  id: string;
  slug: string;
  title: string;
  categorySlug: string;
  subcategory?: string;
  sellerSlug: string;
  price: number;
  oldPrice?: number;
  rating: number;
  reviewCount: number;
  questionCount: number;
  returnDays: 7 | 3;
  /** Prescription medicine: needs an uploaded prescription at checkout. */
  rx?: boolean;
  cod: boolean;
  tint: Tint;
  icon?: string; // legacy, unused: product images are photos
  images?: string[];
  variants?: Variant[];
  about?: string[];
  specs?: { label: string; value: string }[];
  flash?: { sold: number; left: number; maxPerOrder: number };
  createdAt: string;
}

export interface Review {
  id: string;
  productId: string;
  author: string;
  area: string;
  date: string; // ISO
  rating: 1 | 2 | 3 | 4 | 5;
  text: string;
  tag: string;
}

export interface Question {
  id: string;
  productId: string;
  question: string;
  answer: string;
}

export interface Banner {
  id: string;
  pill: string;
  headline: string;
  accent: string;
  copy: string;
  image?: string;
  primaryCta: { label: string; href: string };
  secondaryCta?: { label: string; href: string };
}

export interface FlashSale {
  endsAt: string; // ISO
  productIds: string[];
  upToPercent: number;
}

export interface Voucher {
  code: string;
  kind: "flat" | "free-delivery";
  amount?: number;
  description: string;
}

export interface CartItem {
  productId: string;
  variantId?: string;
  qty: number;
}

export interface OrderEvent {
  key: "confirmed" | "packed" | "with-courier" | "out-for-delivery" | "delivered";
  label: string;
  at?: string; // ISO; undefined = not reached yet
}

export type OrderStatus = "confirmed" | "packed" | "out-for-delivery" | "delivered" | "return-in-progress";

export interface OrderItem {
  productId: string;
  title: string;
  qty: number;
  price: number;
}

export interface Order {
  id: string; // FT-YYMMDD-NNNN
  phone: string;
  sellerSlug: string;
  title: string;
  status: OrderStatus;
  courier?: "Pathao" | "Steadfast" | "RedX";
  codAmount: number;
  placedAt: string;
  eta?: string;
  events: OrderEvent[];
  items?: OrderItem[];
  district?: string;
}

export interface District {
  name: string;
  isDhakaCity: boolean;
  areas: string[];
}

export interface LandingPage {
  slug: string;
  productId: string;
  headline: string;
  accent: string;
  subcopy: string;
  heroImage: string;
  posterImage: string;
  endsInSeconds: number;
  upsell: { title: string; price: number; oldPrice: number };
  features: { title: string; body: string }[];
  reviews: { author: string; area: string; rating: number; text: string }[];
  faq: { q: string; a: string }[];
}

export interface AssistantReply {
  text: string;
  productIds?: string[];
  orderId?: string;
  compare?: boolean;
  chips?: string[];
}
