import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { CardsSection, FaqSection, HeroButtons, StepsSection } from "@/components/info/sections";
import { howToBuy as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/how-to-buy); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("how-to-buy", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function HowToBuy() {
  const c = await getFooterPage("how-to-buy", cStatic);
  return (
    <InfoPageLayout meta={c.meta} extra={<HeroButtons buttons={c.buttons} />}>
      <StepsSection heading={c.stepsHeading} steps={c.steps} />
      <CardsSection heading={c.knowHeading} items={c.know} cols={3} />
      <FaqSection heading={c.faqHeading} items={c.faq} />
    </InfoPageLayout>
  );
}
