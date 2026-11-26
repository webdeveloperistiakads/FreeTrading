import type { Metadata } from "next";
import { PlansView } from "@/components/info/PlansView";
import { plansPage as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";
import { apiEnabled } from "@/lib/api/client";
import { fetchSellerPlans } from "@/lib/api/catalog";
import { orFallback } from "@/lib/api/fallback";

// The text and the plans come from the backend; the built-in ones are used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("seller/plans", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function PlansPage() {
  const plans = apiEnabled ? await fetchSellerPlans().catch((error) => orFallback("seller plans", error, () => [])) : [];
  return <PlansView live={plans.length > 0 ? plans : undefined} />;
}
