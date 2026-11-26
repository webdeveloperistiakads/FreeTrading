import type { Metadata } from "next";
import { PlansView } from "@/components/info/PlansView";
import { plansPage as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/seller/plans); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("seller/plans", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function PlansPage() {
  const c = await getFooterPage("seller/plans", cStatic);
  return <PlansView />;
}
