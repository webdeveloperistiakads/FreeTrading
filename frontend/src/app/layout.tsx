import type { Metadata } from "next";
import { Plus_Jakarta_Sans, Noto_Sans_Bengali } from "next/font/google";
import { ViewTransitions } from "next-view-transitions";
import { Toaster } from "@/components/ui/overlays";
import { TruckSplash } from "@/components/loading/TruckSplash";
import { TruckSvg } from "@/components/loading/truck-splash.svg";
import { RouteProgress } from "@/components/ui/route-progress";
import { NavMarkers } from "@/components/ui/nav-markers";
import { site } from "@/config/site";
import "./globals.css";

// One typeface for the whole site, exposed as --font-jakarta and set on <body> in globals.css.
const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-jakarta",
  display: "swap",
});

// Plus Jakarta Sans has no ৳ glyph. Noto Sans Bengali supplies it; only the .taka span uses this font,
// so no Bangla text is ever rendered with it. Weight is variable so ৳ matches the digits.
const taka = Noto_Sans_Bengali({ subsets: ["bengali"], variable: "--font-taka", display: "swap" });

export const metadata: Metadata = {
  metadataBase: new URL(site.url),
  title: { default: "Freya Trading — Verified sellers. Pay when it arrives.", template: "%s · Freya Trading" },
  description:
    "A trust-first marketplace for Bangladesh. Verified sellers, cash on delivery, and the fee and return window on every product.",
  icons: {
    icon: [
      { url: "/brand/favicon-32.png", sizes: "32x32", type: "image/png" },
      { url: "/brand/favicon.png", sizes: "512x512", type: "image/png" },
    ],
    apple: "/brand/apple-touch-icon.png",
  },
  openGraph: { siteName: site.name, type: "website", locale: "en_BD" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <ViewTransitions>
    <html lang="en" data-theme="matte" className={`${jakarta.variable} ${taka.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: `try{var d=document.documentElement,t=localStorage.getItem("ft-theme");if(t==="deep"||t==="matte")d.dataset.theme=t;if(location.pathname==="/"&&!location.hash&&!/bot|crawl|spider|lighthouse|prerender|preview|headlesschrome|pagespeed|moto g power/i.test(navigator.userAgent)){var m=matchMedia("(prefers-reduced-motion: reduce)").matches?"reduced":sessionStorage.getItem("ft-truck")?"short":"full";d.setAttribute("data-truck",m);window.__ftT0=performance.now()}}catch(e){}` }} />
      </head>
      <body suppressHydrationWarning>
        <TruckSplash><TruckSvg /></TruckSplash>
        <RouteProgress />
        <NavMarkers />
        {children}
        <Toaster />
      </body>
    </html>
    </ViewTransitions>
  );
}
