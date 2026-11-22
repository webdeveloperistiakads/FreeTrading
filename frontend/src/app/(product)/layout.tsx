import { UtilityBar } from "@/components/layout/utility-bar";
import { Header } from "@/components/layout/header";
import { CategoryNav } from "@/components/layout/category-nav";
import { FooterCompact } from "@/components/layout/footer";
import { FreyaAILazy } from "@/components/ai/freya-ai-lazy";
import { getCategories } from "@/lib/api";

export default async function ProductLayout({ children }: { children: React.ReactNode }) {
  const categories = await getCategories();
  return (
    <>
      <UtilityBar />
      <Header categories={categories} />
      <CategoryNav categories={categories} />
      <main id="main" className="pb-20 sm:pb-0">{children}</main>
      <FooterCompact />
      <FreyaAILazy />
    </>
  );
}
