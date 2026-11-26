/**
 * The public address of the site: the ONE place the frontend knows a domain. Set SITE_URL when
 * building (next.config.ts hands it to the browser too); the backend has the setting of the same name.
 */
export const SITE_URL = (process.env.SITE_URL || "https://freyatradingbd.com").replace(/\/+$/, "");

/** "https://www.example.com/x" -> "example.com", for text such as emails and footers. */
export const SITE_DOMAIN = new URL(SITE_URL).host.replace(/^www\./, "");
