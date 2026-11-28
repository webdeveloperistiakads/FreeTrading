import { NextResponse, type NextRequest } from "next/server";
import removed from "../mock/removed-products.json";
import { ADMIN_PATH, ADMIN_ROUTE } from "./config/admin";

const removedSlugs = new Set(removed.map((r) => r.slug));

/**
 *  - NEXT_PUBLIC_MAINTENANCE=true: every page is served as /maintenance with status 503 and Retry-After.
 *  - A product that was removed for good is served with status 410 (the product page draws the "left the shelf" screen).
 */
export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;

  if (process.env.NEXT_PUBLIC_MAINTENANCE === "true") {
    const end = Date.parse(process.env.NEXT_PUBLIC_MAINTENANCE_END ?? "");
    const retry = Number.isFinite(end) ? Math.max(60, Math.ceil((end - Date.now()) / 1000)) : 3600;
    const url = req.nextUrl.clone();
    url.pathname = "/maintenance";
    url.search = "";
    return NextResponse.rewrite(url, { status: 503, headers: { "Retry-After": String(retry), "Cache-Control": "no-store" } });
  }

  // The staff panel lives at a private address (config/admin.ts) and is served from /internal-admin,
  // which cannot be asked for directly.
  if (pathname === ADMIN_ROUTE || pathname.startsWith(`${ADMIN_ROUTE}/`)) {
    const url = req.nextUrl.clone();
    url.pathname = "/_not-found";
    return NextResponse.rewrite(url, { status: 404 });
  }
  if (pathname === ADMIN_PATH || pathname.startsWith(`${ADMIN_PATH}/`)) {
    const rest = pathname.slice(ADMIN_PATH.length);
    const signedIn = req.cookies.has("freya_access") || req.cookies.has("freya_csrf");
    if (!signedIn && rest !== "/login") {
      const url = req.nextUrl.clone();
      url.pathname = `${ADMIN_PATH}/login`;
      url.search = `?next=${encodeURIComponent(pathname)}`;
      return NextResponse.redirect(url);
    }
    const url = req.nextUrl.clone();
    url.pathname = `${ADMIN_ROUTE}${rest}`;
    return NextResponse.rewrite(url, { headers: { "X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store" } });
  }

  // Only these need an account. Everything else (browse, search, products, Medicine, help, track order) stays open.
  // The login cookie (freya_access) lasts 15 minutes, the CSRF cookie as long as the 30 day session. A page
  // is let in with either: with only the CSRF cookie the page refreshes the login on load (see AuthProvider).
  const loggedIn = req.cookies.has("freya_access") || req.cookies.has("freya_csrf");
  if (/^\/(checkout|cart|account|orders|invoices|wishlist)(\/|$)/.test(pathname) && !loggedIn) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.search = `?next=${encodeURIComponent(pathname + req.nextUrl.search)}`;
    return NextResponse.redirect(url);
  }

  // The Seller Center (not its public login, plans and policy pages). A new seller makes an account first.
  if (/^\/seller(\/(register|shop|kyc|balance|ledger|payouts|payout-accounts|my-plan|team|products|inventory|orders|returns|reviews|questions)(\/|$)|\/?$)/.test(pathname) && !loggedIn) {
    const url = req.nextUrl.clone();
    url.pathname = pathname.startsWith("/seller/register") ? "/signup" : "/seller/login";
    url.search = `?next=${encodeURIComponent(pathname + req.nextUrl.search)}`;
    return NextResponse.redirect(url);
  }

  const m = /^\/p\/([^/]+)\/?$/.exec(pathname);
  if (m && removedSlugs.has(decodeURIComponent(m[1] as string))) {
    return NextResponse.rewrite(req.nextUrl.clone(), { status: 410, headers: { "Cache-Control": "no-store" } });
  }
  return NextResponse.next();
}

export const config = {
  // pages only: not Next internals, API routes or files with an extension
  matcher: ["/((?!_next/|api/|brand/|images/|.*\\..*).*)"],
};
