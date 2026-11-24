import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { ContactView } from "@/components/info/ContactView";
import { contact as c } from "@/lib/content/footer-pages";

export const metadata: Metadata = { title: c.meta.title, description: c.meta.lead };

export default function ContactPage() {
  return (
    <InfoPageLayout meta={c.meta}>
      <ContactView />
    </InfoPageLayout>
  );
}
