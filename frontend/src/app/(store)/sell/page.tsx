import type { Metadata } from "next";
import { Check } from "@phosphor-icons/react/ssr";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { SectionHead } from "@/components/info/parts";
import { CardsSection, FaqSection, HeroButtons, StepsSection } from "@/components/info/sections";
import { EarningsCalculator } from "@/components/info/SellClient";
import { sellPage as c } from "@/lib/content/footer-pages";

export const metadata: Metadata = { title: c.meta.title, description: c.meta.lead };

export default function SellPage() {
  return (
    <InfoPageLayout
      meta={c.meta}
      extra={
        <>
          <HeroButtons buttons={c.buttons} />
          <ul className="i-ticks">
            {c.ticks.map((t) => <li key={t} className="flex items-center gap-1.5"><Check size="1rem" weight="bold" className="text-[var(--ok)]" aria-hidden="true" />{t}</li>)}
          </ul>
        </>
      }
    >
      <CardsSection heading={c.whyHeading} items={c.why} cols={4} />
      <StepsSection heading={c.stepsHeading} steps={c.steps} />
      <section className="grid gap-4">
        <SectionHead title={c.calc.heading} sub={c.calc.text} />
        <EarningsCalculator />
      </section>
      <FaqSection heading={c.faqHeading} items={c.faq} />
    </InfoPageLayout>
  );
}
