import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { CardsSection, FaqSection, HeroButtons, StepsSection } from "@/components/info/sections";
import { howToBuy as c } from "@/lib/content/footer-pages";

export const metadata: Metadata = { title: c.meta.title, description: c.meta.lead };

export default function HowToBuy() {
  return (
    <InfoPageLayout meta={c.meta} extra={<HeroButtons buttons={c.buttons} />}>
      <StepsSection heading={c.stepsHeading} steps={c.steps} />
      <CardsSection heading={c.knowHeading} items={c.know} cols={3} />
      <FaqSection heading={c.faqHeading} items={c.faq} />
    </InfoPageLayout>
  );
}
