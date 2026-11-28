import type { Metadata } from "next";
import { PlansView } from "@/components/info/PlansView";
import { plansPage as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage, getSellerPlans } from "@/lib/api";

// The text and the plans come from the backend.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("seller/plans", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function PlansPage() {
  const plans = await getSellerPlans();
  return <PlansView live={plans?.length ? plans : undefined} />;
}
