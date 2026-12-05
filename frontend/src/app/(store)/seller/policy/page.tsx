import type { Metadata } from "next";
import { LegalLayout } from "@/components/info/LegalLayout";
import { sellerPolicy as docStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/seller/policy); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const doc = await getFooterPage("seller/policy", docStatic);
  return { title: doc.meta.title, description: doc.meta.lead };
}

export default async function Page() {
  const doc = await getFooterPage("seller/policy", docStatic);
  return <LegalLayout doc={doc} />;
}
