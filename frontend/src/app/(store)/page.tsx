import Link from "next/link";
import { ArrowRight, Truck, Zap } from "lucide-react";
import { getHomeData, getSellers } from "@/lib/api";
import { t } from "@/lib/messages";
import { placeholders } from "@/config/site";
import { HeroCarousel } from "@/components/home/hero-carousel";
import { BestSellers } from "@/components/home/best-sellers";
import { TrustStrip } from "@/components/layout/trust-strip";
import { ProductCard } from "@/components/product/product-card";
import { Countdown } from "@/components/ui/countdown";
import { ButtonLink } from "@/components/ui/button";
import { getIcon, tintClass } from "@/components/ui/icon-map";
import { cn } from "@/lib/utils";

export default async function HomePage() {
  const [home, sellers] = await Promise.all([getHomeData(), getSellers()]);

  return (
    <div className="container-page space-y-10 py-6">
      {/* a. Hero grid */}
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <HeroCarousel banners={home.banners} />
        <div className="grid gap-4">
          <Link href="/flash-sale" className="flex flex-col justify-between rounded-hero bg-brand p-6 text-white">
            <div className="eyebrow">{t.hero.flashEyebrow}</div>
            <div className="my-4"><Countdown endsAt={home.flashSale.endsAt} size="lg" /></div>
            <div className="flex items-center gap-1.5 text-sm font-semibold">
              Up to {home.flashSale.upToPercent}% off · limited stock <ArrowRight size={16} aria-hidden="true" />
            </div>
          </Link>
          <Link href="/coming-soon" className="flex flex-col justify-between rounded-hero border border-line bg-surface p-6">
            <div className="eyebrow text-brand">{t.hero.sellersEyebrow}</div>
            <div className="my-3 font-display text-2xl font-extrabold leading-tight">{t.hero.sellersCopy}</div>
            <div className="flex items-center gap-1.5 text-sm font-semibold text-brand">{t.hero.sellersCta} <ArrowRight size={16} aria-hidden="true" /></div>
          </Link>
        </div>
      </div>

      {/* b. Trust strip */}
      <TrustStrip />

      {/* c. Shop by category */}
      <section aria-labelledby="shop-by-category" className="space-y-4">
        <div className="flex items-end justify-between">
          <h2 id="shop-by-category" className="text-[28px]">{t.sections.shopByCategory}</h2>
          <Link href="/c/electronics" className="text-sm font-semibold text-brand hover:underline">{t.sections.allCategoriesLink} →</Link>
        </div>
        <ul className="grid grid-cols-3 gap-3 md:grid-cols-4 lg:grid-cols-8">
          {home.categories.map((c) => {
            const Icon = getIcon(c.icon);
            return (
              <li key={c.slug}>
                <Link href={`/c/${c.slug}`} className="flex flex-col items-center gap-2 rounded-card p-2 text-center hover:bg-surface">
                  <span className={cn("flex size-16 items-center justify-center rounded-full", tintClass[c.tint])}>
                    <Icon size={28} strokeWidth={1.4} aria-hidden="true" />
                  </span>
                  <span className="text-[13px] font-semibold leading-tight">{c.name}</span>
                  <span className="text-[11px] text-muted">{c.productCount} products</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </section>

      {/* d. Flash sale band */}
      <section aria-labelledby="flash-sale" className="rounded-hero bg-black/5 p-5 md:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 id="flash-sale" className="flex items-center gap-2 text-[28px]"><Zap className="fill-brand text-brand" aria-hidden="true" /> {t.sections.flashSale}</h2>
            <span className="text-sm text-muted">{t.sections.flashEnding}</span>
            <Countdown endsAt={home.flashSale.endsAt} size="sm" />
          </div>
          <ButtonLink href="/flash-sale" variant="outline" size="sm">{t.sections.seeAllDeals}</ButtonLink>
        </div>
        <div className="no-scrollbar -mx-1 flex gap-3 overflow-x-auto px-1 pb-1 lg:grid lg:grid-cols-6 lg:overflow-visible">
          {home.flashProducts.map((p) => (
            <div key={p.id} className="w-44 shrink-0 lg:w-auto"><ProductCard product={p} variant="flash" seller={sellers.find((s) => s.slug === p.sellerSlug)} /></div>
          ))}
        </div>
      </section>

      {/* e. Promo pair */}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="relative overflow-hidden rounded-hero bg-slate-deep p-8 text-white">
          <div className="eyebrow text-brand">{t.promo.dateEyebrow}</div>
          <h2 className="mt-2 text-3xl">{t.promo.dateTitle}</h2>
          <p className="mt-2 text-sm text-white/75">{placeholders.campaignDates} · {t.promo.dateCopy}</p>
          <div aria-hidden="true" className="pointer-events-none absolute -bottom-6 right-4 font-display text-[110px] font-extrabold leading-none text-brand">11.11</div>
        </div>
        <div className="flex items-center justify-between gap-4 rounded-hero border border-line bg-surface p-8">
          <div>
            <div className="eyebrow text-brand">{t.promo.freeEyebrow}</div>
            <h2 className="mt-2 text-2xl">Free delivery on orders over ৳{placeholders.freeDeliveryAmount}</h2>
            <p className="mt-2 text-sm text-muted">{t.promo.freeTitle}</p>
          </div>
          <span className="flex size-20 shrink-0 items-center justify-center rounded-full border-2 border-dashed border-brand text-brand" aria-hidden="true"><Truck size={32} strokeWidth={1.5} /></span>
        </div>
      </div>

      {/* f. Best sellers */}
      <BestSellers sellers={sellers} />

      {/* g. Seller banner */}
      <section aria-labelledby="seller-center" className="rounded-hero bg-slate p-6 text-white md:p-10">
        <div className="grid gap-6 lg:grid-cols-[1.2fr_2fr]">
          <div>
            <div className="eyebrow text-brand">{t.sellerBanner.eyebrow}</div>
            <h2 id="seller-center" className="mt-2 text-3xl">{t.sellerBanner.title}</h2>
            <p className="mt-3 text-sm leading-relaxed text-white/80">{t.sellerBanner.copy}</p>
            <div className="mt-5 flex flex-wrap items-center gap-4">
              <ButtonLink href="/coming-soon">{t.sellerBanner.cta}</ButtonLink>
              <span className="text-sm text-white/70">Plans from {placeholders.planPrice}/month</span>
            </div>
          </div>
          <ol className="grid gap-3 sm:grid-cols-2">
            {t.sellerBanner.steps.map((s, i) => (
              <li key={s.title} className="rounded-card bg-white/8 p-4">
                <div className="font-display text-lg font-extrabold text-brand">{String(i + 1).padStart(2, "0")}</div>
                <div className="mt-1 text-sm font-bold">{s.title}</div>
                <p className="mt-1 text-[13px] text-white/75">{s.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>
    </div>
  );
}
