import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { InfoTile, SectionHead } from "@/components/info/parts";
import { ChatButton } from "@/components/info/ChatButton";
import { HelpSearch } from "@/components/info/HelpSearch";
import { CardsSection, CtaBand, FaqSection } from "@/components/info/sections";
import { help as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/help); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("help", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function HelpPage() {
  const c = await getFooterPage("help", cStatic);
  return (
    <InfoPageLayout meta={c.meta} extra={<HelpSearch {...c.search} />}>
      <section className="grid gap-4">
        <SectionHead title={c.actionsHeading} />
        <div className="i-grid i-g3">
          {c.actions.map((a, i) =>
            a.href ? (
              <InfoTile key={a.title} n={i + 1} title={a.title} text={a.text} href={a.href} />
            ) : (
              <ChatButton key={a.title} className="i-tile hov text-left">
                <span className="i-ico"><b className="i-num">{String(i + 1).padStart(2, "0")}</b></span>
                <h3>{a.title}</h3>
                <p>{a.text}</p>
              </ChatButton>
            ),
          )}
        </div>
      </section>
      <CardsSection heading={c.topicsHeading} items={c.topics} cols={4} />
      <FaqSection heading={c.faqHeading} items={c.faq} />
      <CtaBand cta={c.cta} />
    </InfoPageLayout>
  );
}
