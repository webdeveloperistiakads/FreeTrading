import type { Metadata } from "next";
import { getCategories } from "@/lib/api";
import { CategoriesView } from "@/components/categories/CategoriesView";
import { Breadcrumb } from "@/components/ui/overlays";

export const metadata: Metadata = { title: "All categories", description: "Browse every category on Freya Trading." };

export default async function CategoriesPage() {
  const categories = await getCategories();
  const total = categories.reduce((n, c) => n + c.productCount, 0);
  return (
    <div className="container-page py-6">
      <div className="mb-2 space-y-2">
        <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Categories" }]} />
        <h1 className="title-in" style={{ fontSize: "clamp(1.9rem, 2.4rem, 3.4rem)", fontWeight: 800, letterSpacing: "-0.035em", lineHeight: 1.1 }}>All categories</h1>
        <p className="text-muted">
          <b className="text-ink">{categories.length}</b> categories and <b className="text-ink">{total.toLocaleString("en-US")}</b> products from verified sellers
        </p>
      </div>
      <CategoriesView categories={categories} />
    </div>
  );
}
