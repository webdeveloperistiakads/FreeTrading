import type { Metadata } from "next";
import { InfoShell } from "@/components/info/InfoPageLayout";
import { SellerLogin } from "@/components/info/SellerLogin";
import { sellerLogin as c } from "@/lib/content/footer-pages";

export const metadata: Metadata = { title: c.meta.title, description: c.meta.lead };

export default function SellerLoginPage() {
  return (
    <InfoShell meta={c.meta}>
      <SellerLogin />
    </InfoShell>
  );
}
