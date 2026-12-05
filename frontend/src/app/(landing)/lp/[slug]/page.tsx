import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getLandingPage, getProduct, getReviews } from "@/lib/api";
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

// Prices and stock come from the shop, so the page is rebuilt often.
export const revalidate = 60;

export default async function LandingPageRoute({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const page = await getLandingPage(slug);
  if (!page) notFound();
  const endsAt = new Date(Date.now() + page.endsInSeconds * 1000).toISOString();
  // The real products: what is shown here is what the order charges.
  const [product, extra] = await Promise.all([getProduct(page.product.slug), page.upsell.slug ? getProduct(page.upsell.slug) : null]);
  const shown = product ?? page.product;
  const reviews = await getReviews(shown.id, shown.reviewCount);
  return <LandingView page={page} product={shown} extra={extra} endsAt={endsAt} reviews={reviews} />;
}
