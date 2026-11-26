import type { Metadata } from "next";
import { getCategories, getSellers } from "@/lib/api";
import { Listing, PageHead } from "@/components/product/listing";
import { Breadcrumb } from "@/components/ui/overlays";

// shops and prices come from the API: rebuild the page in the background once a minute
export const revalidate = 60;

export const metadata: Metadata = { title: "Search", robots: { index: false } };

export default async function SearchPage({ searchParams }: { searchParams: Promise<{ q?: string; c?: string }> }) {
  const { q = "", c } = await searchParams;
  const [categories, sellers] = await Promise.all([getCategories(), getSellers()]);
  const title = q ? `Results for "${q}"` : "All products";
  return (
    <div className="container-page py-6">
      <PageHead title={title} crumbs={<Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Search" }]} />} />
      <Listing key={`${q}|${c ?? ""}`} base={{ q: q || undefined, category: c || undefined }} sellers={sellers} categories={categories} />
    </div>
  );
}
