import type { Metadata } from "next";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { SectionHead } from "@/components/info/parts";
import { CountUp } from "@/components/info/client";
import { CardsSection, CtaBand, TextBlock } from "@/components/info/sections";
import { about as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/about); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("about", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function About() {
  const c = await getFooterPage("about", cStatic);
  return (
    <InfoPageLayout meta={c.meta}>
      <div className="i-grid i-g4">
        {c.stats.map((s) => (
          <div key={s.label} className="i-card text-center">
            <div className="text-[2.25rem] font-extrabold leading-none tracking-tight text-brand">
              <CountUp to={s.value} suffix={s.suffix} decimals={"decimals" in s ? s.decimals : 0} />
            </div>
            <div className="mt-2 text-[0.8438rem] text-muted">{s.label}</div>
          </div>
        ))}
      </div>

      <TextBlock heading={c.whyHeading} paragraphs={c.why} />
      <CardsSection heading={c.standHeading} items={c.stand} cols={3} />

      <section className="grid gap-6">
        <SectionHead title={c.journeyHeading} />
        <ol className="relative grid gap-6 md:grid-cols-4">
          <div aria-hidden="true" className="absolute left-0 right-0 top-[0.4375rem] hidden h-0.5 md:block" style={{ background: "linear-gradient(90deg, var(--brand) 75%, var(--border) 75%)" }} />
          {c.journey.map((j, i) => (
            <li key={j.year} className="relative">
              <span className="relative z-10 block size-4 rounded-full border-[3px] bg-[var(--bg)]" style={{ borderColor: i < 3 ? "var(--brand)" : "var(--border)" }} />
              <div className="mt-3 text-[0.9375rem] font-extrabold text-brand">{j.year}</div>
              <p className="mt-1 text-[0.8438rem] text-muted">{j.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <CtaBand cta={c.cta} />
    </InfoPageLayout>
  );
}
