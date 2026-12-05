import { NextResponse, type NextRequest } from "next/server";
import removed from "../mock/removed-products.json";
import { frontDoor } from "./lib/admin/front-door";

const removedSlugs = new Set(removed.map((r) => r.slug));

/**
 *  - NEXT_PUBLIC_MAINTENANCE=true: every page is served as /maintenance with status 503 and Retry-After.
 *  - A product that was removed for good is served with status 410 (the product page draws the "left the shelf" screen).
 */
export async function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  // files and API addresses are only here for the staff panel (see the matcher below)
  const plainFile = pathname.startsWith("/api/") || pathname.includes(".");

  if (process.env.NEXT_PUBLIC_MAINTENANCE === "true" && !plainFile) {
    const end = Date.parse(process.env.NEXT_PUBLIC_MAINTENANCE_END ?? "");
    const retry = Number.isFinite(end) ? Math.max(60, Math.ceil((end - Date.now()) / 1000)) : 3600;
    const url = req.nextUrl.clone();
    url.pathname = "/maintenance";
    url.search = "";
    return NextResponse.rewrite(url, { status: 503, headers: { "Retry-After": String(retry), "Cache-Control": "no-store" } });
  }

  // The staff panel and its calls, at their private addresses (lib/admin/front-door.ts)
  const staff = await frontDoor(req);
  if (staff) return staff;
  if (plainFile) return NextResponse.next();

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
  // everything but the build's own files and the pictures: the private addresses may end like a file
  matcher: ["/((?!_next/|brand/|images/|fonts/).*)"],
};
