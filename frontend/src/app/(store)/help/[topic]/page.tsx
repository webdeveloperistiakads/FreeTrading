import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import { CaretRight } from "@phosphor-icons/react/ssr";
import { InfoPage, PageKicker, PageTitle, PageLead } from "@/components/info/parts";
import { articlesOf, topicOf, topics } from "@/lib/content/help";

export const generateStaticParams = () => topics.map((t) => ({ topic: t.slug }));

export async function generateMetadata({ params }: { params: Promise<{ topic: string }> }): Promise<Metadata> {
  const t = topicOf((await params).topic);
  return t ? { title: `${t.name} · Help centre`, description: t.blurb } : {};
}

export default async function TopicPage({ params }: { params: Promise<{ topic: string }> }) {
  const t = topicOf((await params).topic);
  if (!t) notFound();
  const list = articlesOf(t.slug);
  return (
    <InfoPage group="Customer care" groupHref="/help" page={t.name} narrow>
      <header>
        <PageKicker icon={t.icon}>Help centre</PageKicker>
        <PageTitle>{t.name}</PageTitle>
        <PageLead>{t.blurb}</PageLead>
      </header>
      <div className="grid gap-3">
        {list.map((a) => (
          <Link key={a.slug} href={`/help/${t.slug}/${a.slug}`} className="i-tile hov flex items-center gap-4">
            <span className="flex-1"><b className="block text-[0.9688rem]">{a.title}</b><span className="text-[0.8438rem] text-muted">{a.summary}</span></span>
            <CaretRight size="1.125rem" aria-hidden="true" className="text-muted" />
          </Link>
        ))}
      </div>
    </InfoPage>
  );
}
