import { UtilityBar } from "@/components/layout/utility-bar";
import { Header } from "@/components/layout/header";
import { CategoryNav } from "@/components/layout/category-nav";
import { Footer } from "@/components/layout/footer";
import { FreyaAILazy } from "@/components/ai/freya-ai-lazy";
import { PageLoaderHost } from "@/components/loading/PageLoader";
import { getCategories } from "@/lib/api";

export default async function StoreLayout({ children }: { children: React.ReactNode }) {
  const categories = await getCategories();
  return (
    <>
      <PageLoaderHost />
      <UtilityBar />
      <Header categories={categories} />
      <CategoryNav categories={categories} />
      <main id="main">{children}</main>
      <Footer />
      <FreyaAILazy />
    </>
  );
}
