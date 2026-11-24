import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import { InfoPage, PageKicker, PageTitle } from "@/components/info/parts";
import { Helpful } from "@/components/info/Helpful";
import { articleOf, articles, articlesOf, topicOf } from "@/lib/content/help";

export const generateStaticParams = () => articles.map((a) => ({ topic: a.topic, slug: a.slug }));

export async function generateMetadata({ params }: { params: Promise<{ topic: string; slug: string }> }): Promise<Metadata> {
  const { topic, slug } = await params;
  const a = articleOf(topic, slug);
  return a ? { title: `${a.title} · Help centre`, description: a.summary } : {};
}

export default async function ArticlePage({ params }: { params: Promise<{ topic: string; slug: string }> }) {
  const { topic, slug } = await params;
  const a = articleOf(topic, slug);
  const t = topicOf(topic);
  if (!a || !t) notFound();
  const related = articlesOf(topic).filter((x) => x.slug !== slug).slice(0, 3);
  return (
    <InfoPage group="Help centre" groupHref="/help" page={a.title} narrow>
      <p className="-mt-3 text-[0.8125rem] text-muted">
        <Link href={`/help/${t.slug}`} className="font-semibold text-brand hover:underline">{t.name}</Link>
      </p>
      <header>
        <PageKicker icon={t.icon}>{t.name}</PageKicker>
        <PageTitle>{a.title}</PageTitle>
      </header>
      <article className="i-card grid gap-4 !p-7">
        {a.body.map((p) => <p key={p} className="text-[0.9688rem] leading-relaxed">{p}</p>)}
      </article>
      <Helpful />
      {related.length > 0 && (
        <section>
          <h2 className="i-h2 mb-3 !text-[1.125rem]">Related articles</h2>
          <div className="grid gap-3">
            {related.map((r) => (
              <Link key={r.slug} href={`/help/${r.topic}/${r.slug}`} className="i-tile hov !py-3.5">
                <b className="text-[0.9062rem]">{r.title}</b>
              </Link>
            ))}
          </div>
        </section>
      )}
    </InfoPage>
  );
}
