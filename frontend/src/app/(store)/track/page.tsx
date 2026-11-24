import type { Metadata } from "next";
import { TrackForm } from "@/components/order/track-form";
import { Breadcrumb } from "@/components/ui/overlays";
import { site } from "@/config/site";

export const metadata: Metadata = { title: "Track your order", description: "Follow any order with your phone number and order ID. No login needed." };

export default async function TrackPage({ searchParams }: { searchParams: Promise<{ id?: string }> }) {
  const { id } = await searchParams;
  return (
    <div className="container-page max-w-3xl space-y-6 py-8">
      <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Track order" }]} />
      <div>
        <h1 className="text-[2.125rem] md:text-[2.5rem]">Track your order</h1>
        <p className="mt-2 text-muted">Follow any order with your phone number and order ID. No login needed. Couriers: {site.couriers.join(", ")}.</p>
      </div>
      <TrackForm initialId={id} />
    </div>
  );
}
