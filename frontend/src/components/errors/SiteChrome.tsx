import { UtilityBar } from "@/components/layout/utility-bar";
import { Header } from "@/components/layout/header";
import { CategoryNav } from "@/components/layout/category-nav";
import { Footer } from "@/components/layout/footer";
import { getCategories } from "@/lib/api";

/** The normal site header and footer around an error page (server). */
export async function SiteChrome({ children }: { children: React.ReactNode }) {
  const categories = await getCategories();
  return (
    <>
      <UtilityBar />
      <Header categories={categories} />
      <CategoryNav categories={categories} />
      <main id="main">{children}</main>
      <Footer />
    </>
  );
}
