import type { Metadata } from "next";
import { getCategories, getHomeData, getSellers } from "@/lib/api";
import { Listing } from "@/components/product/listing";
import { Breadcrumb } from "@/components/ui/overlays";
import { FlashCountdown } from "@/components/countdown/FlashCountdown";
import { Lightning } from "@/components/ui/icons";

// shops and prices come from the API: rebuild the page in the background once a minute
export const revalidate = 60;

export const metadata: Metadata = { title: "Flash sale", description: "Limited-stock deals from verified sellers. Pay the rider in cash." };

export default async function FlashSalePage() {
  const [home, categories, sellers] = await Promise.all([getHomeData(), getCategories(), getSellers()]);
  return (
    <div className="container-page py-6">
      <div className="mb-6 space-y-3">
        <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Flash sale" }]} />
        <div className="flex flex-wrap items-center gap-4">
          <h1 className="title-in flex items-center gap-2 text-[2.125rem] md:text-[2.5rem]">
            <Lightning size="2.125rem" weight="fill" className="text-brand" aria-hidden="true" /> Flash sale
          </h1>
          <span className="text-sm text-muted">Ending in</span>
          <FlashCountdown endsAt={home.flashSale.endsAt} />
        </div>
        <p className="text-muted">Up to {home.flashSale.upToPercent}% off while stock lasts. A per-order limit applies on every deal.</p>
      </div>
      <Listing base={{ flash: true }} sellers={sellers} categories={categories} />
    </div>
  );
}
