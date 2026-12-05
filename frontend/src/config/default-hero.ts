/**
 * The hero banner the home page shows when there is none to show: the banners come from the backend
 * (the `banners` table, placement "home_hero"), and an empty or failed answer must never leave an
 * empty box. The photo also stands behind any banner that has no picture of its own.
 */
import type { Banner } from "@/types";

export const DEFAULT_HERO_PHOTO = "/images/categories/bags-shoes.jpg";

export const DEFAULT_HERO: Banner = {
  id: "default-hero",
  pill: "COD · No advance payment. Ever.",
  headline: "Verified sellers.",
  accent: "Pay when it arrives.",
  copy: "Shop from KYC-checked sellers across Bangladesh. See the delivery fee and the return window before you order, then pay the rider in cash.",
  image: DEFAULT_HERO_PHOTO,
  primaryCta: { label: "Shop now", href: "/search?q=" },
  secondaryCta: { label: "Sell on Freya", href: "/sell" },
};
