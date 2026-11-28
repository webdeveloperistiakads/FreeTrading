import type { LandingPage, Order, OrderEvent } from "@/types";

/* ---------------- Seeded orders ---------------- */
const ev = (labels: [OrderEvent["key"], string, string?][]): OrderEvent[] => labels.map(([key, label, at]) => ({ key, label, at }));
const allSteps = (reached: number, times: string[]): OrderEvent[] =>
  ev([
    ["confirmed", "Confirmed", times[0]],
    ["packed", "Packed", times[1]],
    ["with-courier", "With courier", times[2]],
    ["out-for-delivery", "Out for delivery", times[3]],
    ["delivered", "Delivered", times[4]],
  ]).map((e, i) => (i < reached ? e : { ...e, at: undefined }));

export const seedOrders: Order[] = [
  {
    id: "FT-261109-0042", phone: "01712345678", sellerSlug: "sound-corner", title: "Wireless earbuds with active noise cancelling", status: "out-for-delivery", courier: "Pathao", codAmount: 1350,
    placedAt: "2026-11-09T04:12:00Z", eta: "Today", district: "Dhaka",
    items: [{ productId: "p1", title: "Wireless earbuds with active noise cancelling", qty: 1, price: 1290 }],
    events: allSteps(4, ["2026-11-09T04:12:00Z", "2026-11-09T08:40:00Z", "2026-11-09T12:05:00Z", "2026-11-09T05:30:00Z"]),
  },
  {
    id: "FT-261109-0061", phone: "01712345678", sellerSlug: "rannaghor-store", title: "Rice cooker 1.8 L, keep-warm", status: "packed", codAmount: 4900,
    placedAt: "2026-11-09T06:20:00Z", eta: "11–12 Nov", district: "Dhaka",
    items: [{ productId: "p16", title: "Rice cooker 1.8 L, keep-warm", qty: 1, price: 2650 }],
    events: allSteps(2, ["2026-11-09T06:20:00Z", "2026-11-09T11:00:00Z"]),
  },
  {
    id: "FT-261028-0187", phone: "01712345678", sellerSlug: "tant-ghar", title: "Women's cotton three-piece, unstitched", status: "delivered", courier: "Steadfast", codAmount: 1910,
    placedAt: "2026-10-28T05:00:00Z", district: "Dhaka",
    items: [{ productId: "p8", title: "Women's cotton three-piece, unstitched", qty: 1, price: 1850 }],
    events: allSteps(5, ["2026-10-28T05:00:00Z", "2026-10-28T09:00:00Z", "2026-10-28T13:00:00Z", "2026-10-30T05:00:00Z", "2026-10-30T09:30:00Z"]),
  },
  {
    id: "FT-261015-0093", phone: "01712345678", sellerSlug: "glow-mart", title: "Vitamin C face serum, 30 ml", status: "return-in-progress", courier: "RedX", codAmount: 750,
    placedAt: "2026-10-15T05:00:00Z", district: "Dhaka",
    items: [{ productId: "p11", title: "Vitamin C face serum, 30 ml", qty: 1, price: 690 }],
    events: allSteps(5, ["2026-10-15T05:00:00Z", "2026-10-15T09:00:00Z", "2026-10-15T13:00:00Z", "2026-10-17T05:00:00Z", "2026-10-17T09:30:00Z"]),
  },
];

/* ---------------- Ad landing pages (add more entries to add more pages) ---------------- */
export const landingPages: LandingPage[] = [
  {
    slug: "earbuds",
    productId: "p1",
    headline: "Noise-cancelling earbuds",
    accent: "pay when it arrives",
    subcopy: "30-hour battery that cuts out bus and street noise. From a verified seller, with a 7-day return.",
    heroImage: "/images/landing/earbuds-hero.jpg",
    posterImage: "/images/landing/video-poster.jpg",
    endsInSeconds: 2 * 3600 + 14 * 60 + 37,
    upsell: { title: "Add a silicone case", slug: "earbud-case-silicone" },
    features: [
      { title: "Less noise, clearer calls", body: "Active noise cancelling cuts the noise of buses, offices and busy roads." },
      { title: "30-hour battery", body: "30 hours with the case. 10 minutes of charging gives 2 hours of music." },
      { title: "Rain and sweat? No problem", body: "IPX5 water resistant, so you can wear them while you work out." },
      { title: "Touch controls", body: "Answer calls and change songs with one tap." },
    ],
    faq: [
      { q: "When do I pay?", a: "Pay the delivery rider in cash after the product is in your hands. No advance payment." },
      { q: "How long does delivery take?", a: "Usually 1–3 days inside Dhaka and 3–5 days outside Dhaka." },
      { q: "What if there's a problem with the product?", a: "You can return it within 7 days. Refunds are paid within 10 days." },
    ],
  },
];
