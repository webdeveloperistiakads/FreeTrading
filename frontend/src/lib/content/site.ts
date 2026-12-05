/**
 * Site facts for the footer pages. Company contacts are not here: the texts hold {COMPANY_...} tokens that are
 * filled from the backend's settings (lib/company.ts). Delivery fees come from the same config the checkout uses.
 */
import { SITE_DOMAIN } from "@/config/site-url";
import { zoneEtaDays, zoneFee } from "@/lib/pricing";

const days = (z: "inside" | "outside") => {
  const [a, b] = zoneEtaDays(z);
  return `${a} to ${b} days`;
};

export const siteInfo = {
  name: "Freya Trading",
  domain: SITE_DOMAIN,
  openingHours: "Saturday to Thursday, 9 AM to 10 PM. Friday, 3 PM to 10 PM.",
  /** Short form used in the CTA bands. */
  openingHoursShort: "Saturday to Thursday 9 AM to 10 PM, and Friday 3 PM to 10 PM",
  policiesLastUpdated: "20 November 2026",
  version: "1.0",
  ticketPrefix: "FT-T-",
  delivery: {
    inside: { name: "Inside Dhaka", fee: zoneFee("inside"), days: days("inside") },
    outside: { name: "Outside Dhaka", fee: zoneFee("outside"), days: days("outside") },
  },
} as const;

/** Is the support desk open now? Dhaka time: Saturday to Thursday 9 AM to 10 PM, Friday 3 PM to 10 PM. */
export function isOpenNow(now = new Date()): boolean {
  const parts = new Intl.DateTimeFormat("en-US", { timeZone: "Asia/Dhaka", weekday: "short", hour: "numeric", hour12: false }).formatToParts(now);
  const wd = parts.find((p) => p.type === "weekday")?.value;
  const h = Number(parts.find((p) => p.type === "hour")?.value ?? 0) % 24;
  return h >= (wd === "Fri" ? 15 : 9) && h < 22;
}
