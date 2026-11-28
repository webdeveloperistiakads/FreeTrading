import type { Metadata } from "next";
import { shopPercent } from "@/lib/format";
import { notFound } from "next/navigation";
import { getAllSlugs, getCategories, getSeller, getSellers } from "@/lib/api";
import { Listing } from "@/components/product/listing";
import { Breadcrumb } from "@/components/ui/overlays";
import { Photo } from "@/components/ui/photo";
import { SealCheck, Star } from "@/components/ui/icons";

// shops and prices come from the API: rebuild the page in the background once a minute
export const revalidate = 60;

export async function generateStaticParams() {
  return (await getAllSlugs()).sellers.map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const s = await getSeller(slug);
  return s ? { title: `${s.name} · Verified seller` } : {};
}

export default async function SellerPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const seller = await getSeller(slug);
  if (!seller) notFound();
  const [categories, sellers] = await Promise.all([getCategories(), getSellers()]);
  const stat = (value: string, label: string) => (
    <div className="rounded-card bg-page px-4 py-3 text-center">
      <div className="text-lg font-bold">{value}</div>
      <div className="text-xs text-muted">{label}</div>
    </div>
  );
  return (
    <div className="container-page space-y-6 py-6">
      <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Sellers" }, { label: seller.name }]} />
      <section className="overflow-hidden rounded-hero border border-line bg-surface">
        <Photo src={seller.image} alt={`${seller.name} storefront`} sizes="1200px" className="h-36 w-full md:h-48" />
        <div className="flex flex-col gap-5 p-6 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-4">
            <span className="flex size-16 items-center justify-center rounded-full bg-strong font-display text-xl font-extrabold text-white">{seller.initials}</span>
            <div>
              <h1 className="text-[1.75rem] md:text-[2rem]">{seller.name}</h1>
              <p className="mt-1 flex flex-wrap items-center gap-3 text-sm text-muted">
                <span className="flex items-center gap-1 font-semibold text-success"><SealCheck size="1.125rem" weight="fill" aria-hidden="true" /> Verified · KYC checked</span>
                <span className="flex items-center gap-1"><Star size="1rem" weight="fill" className="text-star" aria-hidden="true" /> {seller.rating > 0 ? seller.rating : "–"}</span>
                <span>Ships from {seller.district}</span>
              </p>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            {stat(shopPercent(seller.positivePct, seller.rating > 0), "Positive ratings")}
            {stat(shopPercent(seller.shipsIn48hPct, Boolean(seller.ordersCount)), "Ships in 48 h")}
            {stat(shopPercent(seller.returnRatePct, Boolean(seller.ordersCount)), "Return rate")}
          </div>
        </div>
      </section>
      <Listing base={{ seller: slug }} sellers={sellers} categories={categories} lockSeller />
    </div>
  );
}
