import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getAllSlugs, getCategories, getHomeData, getProduct, getProducts, getQuestions, getReviews, getSeller } from "@/lib/api";
import { site } from "@/config/site";
import { isRated } from "@/lib/rating";
import { ProductTop } from "@/components/product/product-top";
import { ProductTabs } from "@/components/product/product-tabs";
import { ProductCard } from "@/components/product/ProductCard";
import { Breadcrumb } from "@/components/ui/overlays";
import { GoneView } from "@/components/errors/ErrorViews";
import removed from "../../../../../mock/removed-products.json";

// Mock data today; refreshed in the background once a minute when the real API replaces it.
export const revalidate = 60;

export async function generateStaticParams() {
  return (await getAllSlugs()).products.map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const gone = removed.find((r) => r.slug === slug);
  if (gone) return { title: "Product no longer available", robots: { index: false, follow: false } };
  const p = await getProduct(slug);
  if (!p) return {};
  const description = `${p.title}. Cash on delivery, ${p.returnDays}-day return, delivery ৳60 in Dhaka and ৳120 outside.`;
  return { title: p.title, description, openGraph: { title: p.title, description, images: p.images?.[0] ? [p.images[0]] : undefined } };
}

export default async function ProductPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  // Removed for good: middleware answers with HTTP 410, this draws the "left the shelf" screen.
  const gone = removed.find((r) => r.slug === slug);
  if (gone) {
    const [sellerOfGone, similar] = await Promise.all([getSeller(gone.sellerSlug), getProducts({ filters: { category: gone.categorySlug }, sort: "best", pageSize: 12 })]);
    return <GoneView product={{ title: gone.title, price: gone.price, image: gone.image, categorySlug: gone.categorySlug, sellerName: sellerOfGone?.name ?? "Verified seller" }} similar={similar.items.filter((x) => x.images?.length)} chrome={190} />;
  }
  const product = await getProduct(slug);
  if (!product) notFound();
  const [seller, categories, reviews, questions, home, more] = await Promise.all([
    getSeller(product.sellerSlug),
    getCategories(),
    getReviews(product.id, product.reviewCount),
    getQuestions(product.id),
    getHomeData(),
    getProducts({ filters: { seller: product.sellerSlug }, pageSize: 6 }),
  ]);
  if (!seller) notFound();
  const category = categories.find((c) => c.slug === product.categorySlug);
  const crumbs = [
    { label: "Home", href: "/" },
    ...(category ? [{ label: category.name, href: `/c/${category.slug}` }] : []),
    ...(product.subcategory ? [{ label: product.subcategory }] : []),
    { label: product.title.split(",")[0] ?? product.title },
  ];
  const jsonLd = [
    {
      "@context": "https://schema.org",
      "@type": "Product",
      name: product.title,
      image: product.images?.map((i) => `${site.url}${i}`),
      brand: { "@type": "Brand", name: seller.name },
      ...(isRated(product) ? { aggregateRating: { "@type": "AggregateRating", ratingValue: product.rating, reviewCount: product.reviewCount } } : {}),
      offers: { "@type": "Offer", priceCurrency: "BDT", price: product.price, availability: "https://schema.org/InStock", url: `${site.url}/p/${product.slug}` },
    },
    {
      "@context": "https://schema.org",
      "@type": "BreadcrumbList",
      itemListElement: crumbs.map((c, i) => ({ "@type": "ListItem", position: i + 1, name: c.label, ...("href" in c && c.href ? { item: `${site.url}${c.href}` } : {}) })),
    },
  ];
  const others = more.items.filter((p) => p.id !== product.id).slice(0, 5);

  return (
    <div className="container-page space-y-8 py-6">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <Breadcrumb items={crumbs} />
      <ProductTop product={{ ...product, questionCount: questions.filter((q) => q.answer).length }} seller={seller} flashEndsAt={home.flashSale.endsAt} />
      <div className="rounded-card border border-line bg-surface p-5 md:p-8">
        <ProductTabs product={product} seller={seller} reviews={reviews} questions={questions} />
      </div>
      {others.length > 0 && (
        <section aria-labelledby="more" className="space-y-4">
          <h2 id="more" className="text-[1.375rem]">More from {seller.name}</h2>
          <div className="pc-grid">
            {others.map((p) => <ProductCard key={p.id} product={p} seller={seller} />)}
          </div>
        </section>
      )}
    </div>
  );
}
