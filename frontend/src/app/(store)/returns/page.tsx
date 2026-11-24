import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { FaqSection, StepsSection, CardsSection } from "@/components/info/sections";
import { ReturnsHeroButtons, ReturnsLists } from "@/components/info/ReturnsView";
import { returns as c } from "@/lib/content/footer-pages";

export const metadata: Metadata = { title: c.meta.title, description: c.meta.lead };

export default function ReturnsPage() {
  return (
    <InfoPageLayout meta={c.meta} extra={<ReturnsHeroButtons buttons={c.buttons} />}>
      <CardsSection heading={c.windowsHeading} items={c.windows} cols={4} />
      <StepsSection heading={c.stepsHeading} steps={c.steps} />
      <ReturnsLists accept={c.accept} reject={c.reject} />
      <FaqSection heading={c.faqHeading} items={c.faq} />
    </InfoPageLayout>
  );
}
