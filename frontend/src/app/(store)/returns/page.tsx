import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { FaqSection, StepsSection, CardsSection } from "@/components/info/sections";
import { ReturnsHeroButtons, ReturnsLists } from "@/components/info/ReturnsView";
import { returns as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/returns); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("returns", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function ReturnsPage() {
  const c = await getFooterPage("returns", cStatic);
  return (
    <InfoPageLayout meta={c.meta} extra={<ReturnsHeroButtons buttons={c.buttons} />}>
      <CardsSection heading={c.windowsHeading} items={c.windows} cols={4} />
      <StepsSection heading={c.stepsHeading} steps={c.steps} />
      <ReturnsLists accept={c.accept} reject={c.reject} />
      <FaqSection heading={c.faqHeading} items={c.faq} />
    </InfoPageLayout>
  );
}
