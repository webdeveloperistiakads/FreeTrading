/**
 * Contact details and site facts for the footer pages. Words in [SQUARE BRACKETS] are placeholders the owner fills in later.
 * The backend replaces this file later. Delivery fees come from the same config the checkout uses.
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
  hotline: "+8801338-433223",
  whatsapp: "[WHATSAPP NUMBER]",
  supportEmail: "webdeveloperistiakads@gmail.com",
  sellerEmail: "[SELLER EMAIL]",
  privacyEmail: "[PRIVACY EMAIL]",
  officeAddress: "Road - 6/A, Sector - 04, Uttara",
  address: "Road - 6/A, Sector - 04, Uttara, Dhaka - 1230, Bangladesh",
  dbid: "[DBID NUMBER]",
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

/** Placeholders such as "[HOTLINE]" are not real values yet: links built from them fall back to "#". */
export const isReal = (v: string) => !v.startsWith("[");
export const digitsOf = (v: string) => v.replace(/\D/g, "");

/** Is the support desk open now? Dhaka time: Saturday to Thursday 9 AM to 10 PM, Friday 3 PM to 10 PM. */
export function isOpenNow(now = new Date()): boolean {
  const parts = new Intl.DateTimeFormat("en-US", { timeZone: "Asia/Dhaka", weekday: "short", hour: "numeric", hour12: false }).formatToParts(now);
  const wd = parts.find((p) => p.type === "weekday")?.value;
  const h = Number(parts.find((p) => p.type === "hour")?.value ?? 0) % 24;
  return h >= (wd === "Fri" ? 15 : 9) && h < 22;
}
