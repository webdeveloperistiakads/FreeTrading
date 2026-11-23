import type { Metadata } from "next";
import { Link } from "@/lib/view-transitions";
import { getCategories } from "@/lib/api";
import { CategoryPhoto } from "@/components/ui/category-photo";
import { Breadcrumb } from "@/components/ui/overlays";

export const metadata: Metadata = { title: "All categories" };

export default async function CategoriesPage() {
  const categories = await getCategories();
  return (
    <div className="container-page py-6">
      <div className="mb-6 space-y-2">
        <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Categories" }]} />
        <h1 className="title-in text-[34px] md:text-[40px]">All categories</h1>
      </div>
      <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
        {categories.map((c) => (
          <li key={c.slug}>
            <Link href={`/c/${c.slug}`} className="flex items-center gap-4 rounded-card border border-line bg-surface p-4 hover:border-ink/30">
              <CategoryPhoto category={c} className="size-16" />
              <span>
                <span className="block text-[15px] font-semibold">{c.name}</span>
                <span className="text-[13px] text-muted">{c.productCount} products</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
