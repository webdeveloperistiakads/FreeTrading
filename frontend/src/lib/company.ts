/**
 * Who runs the site, as the backend says (GET /site-info, from its COMPANY_* settings). Nothing is written here:
 * an empty value means "hide that line".
 *
 * Texts may hold tokens such as {COMPANY_HOTLINE}. fillCompany() puts the values in and removes whatever needs a
 * value that is not set. backend/app/core/company.py follows the same rules.
 */
import type { components } from "@/lib/api/schema";

export type SiteInfo = components["schemas"]["SiteInfoOut"];

export const BRAND = "Freya Trading";

export const emptySiteInfo = (website: string): SiteInfo => ({
  name: BRAND,
  legal_name: "",
  address: "",
  hotline: "",
  whatsapp: "",
  support_email: "",
  seller_email: "",
  privacy_email: "",
  dbid: "",
  trade_licence: "",
  tin: "",
  bin: "",
  vat_enabled: false,
  vat_rate_bps: 1500,
  website,
  commission_rate_bps: 1000,
  plans_enabled: false,
  delivery_inside_poisha: 6000,
  delivery_outside_poisha: 12000,
  online_payment_methods: [],
});

const TOKENS = {
  COMPANY_NAME: "name",
  COMPANY_LEGAL_NAME: "legal_name",
  COMPANY_ADDRESS: "address",
  COMPANY_HOTLINE: "hotline",
  COMPANY_WHATSAPP: "whatsapp",
  COMPANY_SUPPORT_EMAIL: "support_email",
  COMPANY_SELLER_EMAIL: "seller_email",
  COMPANY_PRIVACY_EMAIL: "privacy_email",
  COMPANY_DBID: "dbid",
  COMPANY_TRADE_LICENCE: "trade_licence",
  COMPANY_TIN: "tin",
  COMPANY_BIN: "bin",
} as const;

/** Not a company detail: the commission of a new order, "10" for 10 percent. */
export const commissionPercent = (info: Pick<SiteInfo, "commission_rate_bps">) => String(info.commission_rate_bps / 100);

const TOKEN = new RegExp(`\\{(${[...Object.keys(TOKENS), "COMMISSION_PERCENT"].join("|")})\\}`, "g");

function walk(value: unknown, info: SiteInfo): [unknown, boolean] {
  if (typeof value === "string") {
    let lost = false;
    const text = value.replace(TOKEN, (_, name: keyof typeof TOKENS | "COMMISSION_PERCENT") => {
      const filled = name === "COMMISSION_PERCENT" ? commissionPercent(info) : String(info[TOKENS[name]]);
      lost ||= !filled;
      return filled;
    });
    return [text, lost];
  }
  if (Array.isArray(value)) {
    const kept = value.map((v) => walk(v, info)).filter(([, lost]) => !lost).map(([v]) => v);
    // a list that held something and has nothing left takes its heading with it
    return [kept, value.length > 0 && kept.length === 0];
  }
  // functions (form messages) and other values stay as they are
  if (value && typeof value === "object") {
    let lost = false;
    const kept: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(value)) {
      const [filled, missing] = walk(item, info);
      lost ||= missing;
      if (!missing) kept[key] = filled;
    }
    return [kept, lost];
  }
  return [value, false];
}

/** Fill the tokens in a text or a page. A line, card, block or section that needs an empty value is left out. */
export function fillCompany<T>(value: T, info: SiteInfo): T {
  const [filled, lost] = walk(value, info);
  return (lost && typeof value === "string" ? "" : filled) as T;
}

export const telHref = (phone: string) => `tel:${phone.replace(/[^+\d]/g, "")}`;

/** wa.me wants the country code: 01712345678 -> 8801712345678. */
export function whatsappHref(number: string): string {
  const digits = number.replace(/\D/g, "");
  return `https://wa.me/${digits.startsWith("0") ? `88${digits}` : digits}`;
}

/** The VAT inside a price that includes it, rounded half up to the paisa. Amounts in Taka. */
export function vatIncluded(total: number, rateBps: number): number {
  const poisha = Math.round(total * 100);
  const divisor = 10_000 + rateBps;
  return Math.floor((poisha * rateBps * 2 + divisor) / (2 * divisor)) / 100;
}

/** 1500 -> "15", 750 -> "7.5" */
export const vatPercent = (rateBps: number) => String(rateBps / 100);

/** The lines under the invoice logo, each only when it has something to say. */
export function invoiceCompanyLines(info: SiteInfo, withBin: boolean): string[] {
  const registration = [
    ["Trade licence", info.trade_licence],
    ["TIN", info.tin],
    ["BIN", withBin ? info.bin : ""],
    ["DBID", info.dbid],
  ].filter(([, v]) => v).map(([label, v]) => `${label} ${v}`);
  return [info.legal_name, info.address, registration.join(" · "), [info.support_email, info.hotline].filter(Boolean).join(" · ")].filter(Boolean);
}
