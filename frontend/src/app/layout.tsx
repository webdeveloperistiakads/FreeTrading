import { ThemeProvider } from "@/components/theme/ThemeProvider";
import { AuthProvider } from "@/lib/auth/AuthProvider";
import { AuthGate } from "@/components/auth/AuthGate";
import { loaderPathMap } from "@/lib/page-loaders";
import type { Metadata, Viewport } from "next";
import { Plus_Jakarta_Sans, Noto_Sans_Bengali } from "next/font/google";
import { ViewTransitions } from "@/lib/view-transitions";
import { Toaster } from "@/components/ui/overlays";
import { SplashLoader } from "@/components/loading/SplashLoader";
import { OfflineGate } from "@/components/errors/OfflineGate";
import { RouteProgress } from "@/components/ui/route-progress";
import { NavMarkers } from "@/components/ui/nav-markers";
import { site } from "@/config/site";
import { SiteInfoProvider } from "@/components/site-info";
import { getSiteInfo } from "@/lib/api/site-info";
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

/** Browser UI colour for both themes. */
export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#121418" },
    { media: "(prefers-color-scheme: light)", color: "#F4F5F7" },
  ],
};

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

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const siteInfo = await getSiteInfo();
  return (
    <ViewTransitions>
    <html lang="en" data-theme="dark" className={`${jakarta.variable} ${taka.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: `try{var d=document.documentElement,K="freya-theme",S=localStorage.getItem(K),O=localStorage.getItem("ft-theme");if(S==="deep"||(!S&&O==="deep"))localStorage.setItem(K,"dark");else if(S==="matte"||(!S&&O==="matte"))localStorage.setItem(K,"light");var bot=navigator.webdriver||/bot|crawl|spider|lighthouse/i.test(navigator.userAgent);if(location.pathname==="/"&&!location.hash&&!bot&&!sessionStorage.getItem("freya_splash_seen")){d.setAttribute("data-splash","on")}if(location.pathname.indexOf("/medicine")===0&&!location.hash&&!bot&&!sessionStorage.getItem("freya_capsule_seen")&&d.getAttribute("data-splash")!=="on"){d.setAttribute("data-capsule","on")}var P=${JSON.stringify(loaderPathMap)},pv=P[location.pathname.replace(/\\/+$/,"")];if(pv&&!location.hash&&!bot&&!sessionStorage.getItem("freya_pl_"+pv))d.setAttribute("data-pl",pv)}catch(e){}` }} />
      </head>
      <body suppressHydrationWarning>
        <SplashLoader />
        <OfflineGate />
        <RouteProgress />
        <NavMarkers />
        <SiteInfoProvider value={siteInfo}>
          <ThemeProvider>
            <AuthProvider>
              {children}
              <AuthGate />
            </AuthProvider>
            <Toaster />
          </ThemeProvider>
        </SiteInfoProvider>
      </body>
    </html>
    </ViewTransitions>
  );
}
