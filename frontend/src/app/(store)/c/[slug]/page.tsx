import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getAllSlugs, getCategories, getSellers } from "@/lib/api";
import { Listing, PageHead } from "@/components/product/listing";
import { Breadcrumb } from "@/components/ui/overlays";

// Mock data today; refreshed in the background once a minute when the real API replaces it.
export const revalidate = 60;

export async function generateStaticParams() {
  return (await getAllSlugs()).categories.map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const cat = (await getCategories()).find((c) => c.slug === slug);
  return cat ? { title: cat.name, description: `Shop ${cat.name} from verified sellers. Cash on delivery across Bangladesh.` } : {};
}

export default async function CategoryPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const [categories, sellers] = await Promise.all([getCategories(), getSellers()]);
  const cat = categories.find((c) => c.slug === slug);
  if (!cat) notFound();
  return (
    <div className="container-page py-6">
      <PageHead title={cat.name} crumbs={<Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Categories", href: "/categories" }, { label: cat.name }]} />} />
      <Listing base={{ category: slug }} sellers={sellers} categories={categories} />
    </div>
  );
}
