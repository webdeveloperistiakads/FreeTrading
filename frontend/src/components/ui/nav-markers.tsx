"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";

export type PageType = "home" | "product" | "listing" | "checkout" | "success" | "static" | "landing" | "account" | "track" | "other";

/** Maps a pathname to the page type that picks its animation in globals.css. */
export function pageType(pathname: string): PageType {
  if (pathname === "/") return "home";
  if (pathname.startsWith("/p/")) return "product";
  if (pathname.startsWith("/lp/")) return "landing";
  if (pathname === "/checkout") return "checkout";
  if (pathname.startsWith("/order/")) return "success";
  if (pathname === "/track") return "track";
  if (pathname.startsWith("/account")) return "account";
  if (/^\/(c|s)\//.test(pathname) || ["/search", "/flash-sale", "/wishlist", "/categories", "/cart"].includes(pathname)) return "listing";
  if (/^\/(help|how-to-buy|how-cod-works|track-order|returns|about|contact|terms|privacy|refund-policy|shipping-policy|seller-policy|seller\/(policy|login|plans)|sell|coming-soon)$/.test(pathname)) return "static";
  return "other";
}

const step = (p: string) => (p === "/cart" ? 1 : p === "/checkout" ? 2 : p.startsWith("/order/") ? 3 : 0);

/**
 * Keeps two attributes on <html> so CSS can choose the right page animation:
 *  data-page    the page type currently shown (e.g. "product")
 *  data-nav-to  the page type being navigated TO (set the moment a link is clicked or Back is pressed),
 *               plus data-nav-dir "forward" | "back" for the cart > checkout > order placed flow.
 */
export function NavMarkers() {
  const pathname = usePathname();

  useEffect(() => {
    document.documentElement.dataset.page = pageType(pathname);
  }, [pathname]);

  useEffect(() => {
    const root = document.documentElement;
    const mark = (to: string) => {
      const next = pageType(to);
      root.dataset.navTo = next === "success" ? "checkout" : next === "checkout" ? "checkout" : next;
      const from = step(location.pathname);
      const target = step(to);
      root.dataset.navDir = target && from && target < from ? "back" : "forward";
    };
    const onClick = (e: MouseEvent) => {
      const a = (e.target as HTMLElement | null)?.closest("a");
      if (!a || a.origin !== location.origin) return;
      mark(a.pathname);
    };
    const onPop = () => mark(location.pathname);
    document.addEventListener("click", onClick, true);
    window.addEventListener("popstate", onPop);
    return () => {
      document.removeEventListener("click", onClick, true);
      window.removeEventListener("popstate", onPop);
    };
  }, []);

  return null;
}

