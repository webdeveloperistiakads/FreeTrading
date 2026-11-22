import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getLandingPage } from "@/lib/api";
import { LandingView } from "@/components/landing/landing-view";
import { landingPages } from "@/mock/content";

export function generateStaticParams() {
  return landingPages.map((l) => ({ slug: l.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const page = await getLandingPage(slug);
  return page ? { title: `${page.headline} — pay when it arrives`, description: page.subcopy } : {};
}

export default async function LandingPageRoute({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const page = await getLandingPage(slug);
  if (!page) notFound();
  const endsAt = new Date(Date.now() + page.endsInSeconds * 1000).toISOString();
  return <LandingView page={page} product={page.product} endsAt={endsAt} />;
}
