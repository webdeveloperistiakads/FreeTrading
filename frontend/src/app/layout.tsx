import type { Metadata } from "next";
import { Inter, Inter_Tight } from "next/font/google";
import { Toaster } from "@/components/ui/overlays";
import { site } from "@/config/site";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });
const interTight = Inter_Tight({ subsets: ["latin"], weight: ["800"], variable: "--font-inter-tight", display: "swap" });

export const metadata: Metadata = {
  metadataBase: new URL(site.url),
  title: { default: "Freya Trading — Verified sellers. Pay when it arrives.", template: "%s · Freya Trading" },
  description:
    "A trust-first marketplace for Bangladesh. Verified sellers, cash on delivery, and the fee and return window on every product.",
  openGraph: { siteName: site.name, type: "website", locale: "en_BD" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="deep" className={`${inter.variable} ${interTight.variable}`} suppressHydrationWarning>
      <body>
        {children}
        <Toaster />
      </body>
    </html>
  );
}
