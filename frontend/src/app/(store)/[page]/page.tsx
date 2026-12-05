import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { pages } from "@/content/pages";
import { Accordion, Breadcrumb } from "@/components/ui/overlays";
import { TakaText } from "@/components/ui/money";
import { getSiteInfo } from "@/lib/api/site-info";
import { fillCompany } from "@/lib/company";

export function generateStaticParams() {
  return Object.keys(pages).map((page) => ({ page }));
}

export async function generateMetadata({ params }: { params: Promise<{ page: string }> }): Promise<Metadata> {
  const { page } = await params;
  const p = pages[page];
  return p ? { title: p.title, description: p.intro } : {};
}

export default async function StaticPage({ params }: { params: Promise<{ page: string }> }) {
  const { page } = await params;
  const raw = pages[page];
  if (!raw) notFound();
  // company details come from the backend; a line that needs an empty one is left out
  const p = fillCompany(raw, await getSiteInfo());
  return (
    <article className="container-page max-w-3xl space-y-8 py-8">
      <Breadcrumb items={[{ label: "Home", href: "/" }, { label: p.title }]} />
      <header>
        <h1 className="text-[2.125rem] md:text-[2.5rem]">{p.title}</h1>
        <p className="mt-2 text-lg text-muted"><TakaText>{p.intro}</TakaText></p>
      </header>
      {p.sections.map((s) => (
        <section key={s.heading} className="space-y-3">
          <h2 className="text-[1.375rem]">{s.heading}</h2>
          {s.body.map((b) => <p key={b}><TakaText>{b}</TakaText></p>)}
        </section>
      ))}
      {p.faq && (
        <section className="space-y-3" aria-labelledby="faq">
          <h2 id="faq" className="text-[1.375rem]">Common questions</h2>
          <Accordion items={p.faq.map((f) => ({ q: f.q, a: <TakaText>{f.a}</TakaText> }))} />
        </section>
      )}
    </article>
  );
}
