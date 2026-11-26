/**
 * Client-supplied placeholders. Keep every unconfirmed value here and never invent one.
 * Replace the bracketed strings when the client confirms the real values.
 */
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
 * Cart progress bar target: when the selected items reach this amount the cart shows "free delivery unlocked" and the
 * delivery fee is waived. Mock value for the preview (placeholder ৳[AMOUNT] until the client confirms the real one).
 */
export const FREE_DELIVERY_AT = 3000;

export const site = {
  name: "Freya Trading",
  domain: "freyatradingbd.com",
  url: "https://freyatradingbd.com",
  deliveryFee: { dhaka: 60, outside: 120 },
  eta: { dhaka: "1–3 days", outside: "3–5 days" },
  couriers: ["Pathao", "Steadfast", "RedX"],
} as const;
