import { SITE_DOMAIN } from "./site-url";

/** Legal details printed on every invoice. PLACEHOLDER values: replace with the real company details before launch. */
export const company = {
  legalName: "Freya Trading Ltd.",
  brand: "Freya Trading",
  address: "House 8, Road 11, Banani, Dhaka 1213, Bangladesh",
  tradeLicence: "TRAD/DNCC/012345/2026",
  bin: "004567891-0101",
  email: `support@${SITE_DOMAIN}`,
  phone: "09612-345678",
  website: SITE_DOMAIN,
} as const;
