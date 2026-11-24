import type { Metadata } from "next";
import { LegalLayout } from "@/components/info/LegalLayout";
import { sellerPolicy as doc } from "@/lib/content/footer-pages";

export const metadata: Metadata = { title: doc.meta.title, description: doc.meta.lead };

export default function Page() {
  return <LegalLayout doc={doc} />;
}
