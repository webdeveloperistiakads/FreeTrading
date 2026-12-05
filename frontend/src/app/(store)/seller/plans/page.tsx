import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { CardsSection, FaqSection, HeroButtons, StepsSection } from "@/components/info/sections";
import { plansPage as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";
import { getSiteInfo } from "@/lib/api/site-info";
import { fillCompany } from "@/lib/company";

// The text comes from the backend (GET /pages/seller/plans); the commission is filled in from its setting.
export const revalidate = 60;

async function content() {
  const c = await getFooterPage("seller/plans", cStatic);
  // a database still holding the old plans page is not shown: the built-in text is the page then
  return c.rules ? c : fillCompany(cStatic, await getSiteInfo());
}

export async function generateMetadata(): Promise<Metadata> {
  const c = await content();
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function PricingPage() {
  const c = await content();
  return (
    <InfoPageLayout meta={c.meta} extra={<HeroButtons buttons={c.buttons} />}>
      <CardsSection heading={c.rulesHeading} items={c.rules} cols={3} />
      <StepsSection heading={c.stepsHeading} steps={c.steps} />
      <FaqSection heading={c.faqHeading} items={c.faq} />
    </InfoPageLayout>
  );
}
