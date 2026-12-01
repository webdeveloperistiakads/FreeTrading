/** How products are shown, filtered and priced on the Seller Center screens. */
import type { ProductSummary, SellerProduct } from "@/lib/api/seller";
import type { Tone } from "./orders";

/** Below this many available units a product counts as running low (the server uses the same number). */
export const LOW_STOCK = 5;
export const MAX_PHOTOS = 8;
export const MIN_PHOTO_WIDTH = 800;

export const isLow = (p: Pick<ProductSummary, "stock_available">) => p.stock_available < LOW_STOCK;

export const PRODUCT_FILTERS = {
  All: () => true,
  Active: (p: ProductSummary) => p.status === "active",
  "Low stock": (p: ProductSummary) => p.status === "active" && isLow(p),
  Drafts: (p: ProductSummary) => p.status === "draft",
} satisfies Record<string, (p: ProductSummary) => boolean>;
export type ProductFilter = keyof typeof PRODUCT_FILTERS;

export const countProducts = (list: ProductSummary[]) =>
  Object.fromEntries(Object.entries(PRODUCT_FILTERS).map(([name, test]) => [name, list.filter(test).length])) as Record<ProductFilter, number>;

export const productPill = (p: Pick<ProductSummary, "status" | "stock_available">): [string, Tone] =>
  p.status !== "active" ? ["Hidden", "neutral"] : isLow(p) ? ["Low stock", "warning"] : ["Live", "success"];

/** Why a hidden product is hidden. */
export const HIDDEN_REASON: Record<ProductSummary["status"], string | null> = {
  active: null,
  draft: "Draft",
  pending_review: "In review",
  rejected: "Rejected",
  archived: "Off sale",
};

export type ProductExtra = Pick<SellerProduct, "category_name" | "variants">;

/** What the seller receives for one unit. Commission is rounded half up, as the server does it. */
export function earnings(pricePoisha: number, commissionBps: number) {
  const commission = Math.floor((pricePoisha * commissionBps + 5000) / 10_000);
  return { price: pricePoisha, commission, receive: pricePoisha - commission };
}

/** Why a chosen picture cannot be used, or null. `width` is in pixels. */
export function photoProblem(file: { name: string; type: string; size: number }, width: number): string | null {
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) return `${file.name}: only JPG, PNG or WEBP photos`;
  if (file.size > 5 * 1048576) return `${file.name}: the limit is 5 MB`;
  if (width < MIN_PHOTO_WIDTH) return `${file.name}: it is ${width} px wide. Use at least ${MIN_PHOTO_WIDTH} px`;
  return null;
}

/** The list with the item at `from` moved to `to`. */
export function move<T>(list: readonly T[], from: number, to: number): T[] {
  if (from === to || from < 0 || to < 0 || from >= list.length || to >= list.length) return [...list];
  const next = [...list];
  next.splice(to, 0, ...next.splice(from, 1));
  return next;
}
