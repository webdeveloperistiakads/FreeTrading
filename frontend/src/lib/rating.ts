import { isApiId } from "@/lib/api/catalog";

/** Stars are shown only when real buyers reviewed it. Demo products never show made-up stars. */
export const isRated = (p: { id: string; reviewCount: number }) => p.reviewCount > 0 && isApiId(p.id);

export const reviewsLabel = (n: number) => `${n} review${n === 1 ? "" : "s"}`;
