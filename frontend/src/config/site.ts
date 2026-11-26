/**
 * Client-supplied placeholders. Keep every unconfirmed value here and never invent one.
 * Replace the bracketed strings when the client confirms the real values.
 */
import { SITE_DOMAIN, SITE_URL } from "./site-url";

export const placeholders = {
  campaignDates: "[CAMPAIGN DATES]",
  freeDeliveryAmount: "[AMOUNT]",
  planPrice: "[PLAN PRICE]",
  hotline: "+8801338-433223",
  whatsapp: "[WHATSAPP NUMBER]",
  facebookUrl: "[FACEBOOK URL]",
  instagramUrl: "[INSTAGRAM URL]",
  youtubeUrl: "[YOUTUBE URL]",
  supportEmail: "webdeveloperistiakads@gmail.com",
  dbid: "[DBID NUMBER]",
  warrantyTerms: "[WARRANTY TERMS]",
  riderPhone: "[RIDER PHONE]",
} as const;

/**
 * Numeric threshold for free-delivery vouchers (placeholder ৳[AMOUNT]).
 * null = not confirmed by the client yet, so the FREEDEL voucher has no minimum order in this preview.
 */
export const FREE_DELIVERY_THRESHOLD: number | null = null;

/**
 * Cart progress bar target (order amount that waives the delivery fee). null = off: the backend has no
 * free-delivery rule yet, so the cart must not promise one. Set it only together with the backend rule.
 */
export const FREE_DELIVERY_AT: number | null = null;

export const site = {
  name: "Freya Trading",
  domain: SITE_DOMAIN,
  url: SITE_URL,
  deliveryFee: { dhaka: 60, outside: 120 },
  eta: { dhaka: "1–3 days", outside: "3–5 days" },
  couriers: ["Pathao", "Steadfast", "RedX"],
} as const;
