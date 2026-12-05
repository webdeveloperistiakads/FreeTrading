/** GET /site-info, read by the website's own server and refreshed every minute. */
import { SITE_DOMAIN } from "@/config/site-url";
import { emptySiteInfo, type SiteInfo } from "@/lib/company";
import { API_URL, apiEnabled } from "./client";
import { pauseMs, serverKey } from "./server-fetch";

const TRIES = 4;

export async function getSiteInfo(): Promise<SiteInfo> {
  const empty = emptySiteInfo(SITE_DOMAIN);
  if (!apiEnabled) return empty;
  const key = serverKey(API_URL);
  // a busy backend (while hundreds of pages are built) gets a few more tries
  for (let attempt = 0; attempt < TRIES; attempt++) {
    try {
      const response = await fetch(`${API_URL}/api/v1/site-info`, {
        headers: key ? { "X-Freya-Server-Key": key } : {},
        next: { revalidate: 60 },
      });
      if (response.ok) return { ...empty, ...((await response.json()) as Partial<SiteInfo>) };
    } catch {
      // tried again below
    }
    // while developing, a backend that is switched off is normal: answer at once
    if (process.env.NODE_ENV !== "production") break;
    if (attempt < TRIES - 1) await new Promise((r) => setTimeout(r, pauseMs(attempt, null)));
  }
  // the contact lines are hidden until the backend answers; nothing is made up
  console.warn("site info could not be read");
  return empty;
}
