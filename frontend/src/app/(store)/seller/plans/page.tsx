import type { Metadata } from "next";
import { PlansView } from "@/components/info/PlansView";
import { plansPage as c } from "@/lib/content/footer-pages";

export const metadata: Metadata = { title: c.meta.title, description: c.meta.lead };

export default function PlansPage() {
  return <PlansView />;
}
