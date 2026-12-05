import type { Metadata } from "next";
import { InfoShell } from "@/components/info/InfoPageLayout";
import { SellerLogin } from "@/components/info/SellerLogin";
import { sellerLogin as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/seller/login); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("seller/login", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function SellerLoginPage() {
  const c = await getFooterPage("seller/login", cStatic);
  return (
    <InfoShell meta={c.meta}>
      <SellerLogin />
    </InfoShell>
  );
}
