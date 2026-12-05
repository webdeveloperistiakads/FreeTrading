import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { ContactView } from "@/components/info/ContactView";
import { contact as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/contact); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("contact", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function ContactPage() {
  const c = await getFooterPage("contact", cStatic);
  return (
    <InfoPageLayout meta={c.meta}>
      <ContactView />
    </InfoPageLayout>
  );
}
