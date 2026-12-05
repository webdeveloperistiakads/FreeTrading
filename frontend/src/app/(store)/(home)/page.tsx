import { Link } from "@/lib/view-transitions";
import { ArrowRight, Check, FeatureIcon, Lightning, Money, Package, SealCheck, Storefront, Truck, type Icon } from "@/components/ui/icons";
import { ViewAllButton } from "@/components/ui/ViewAllButton";
import { ShopByCategory } from "@/components/home/ShopByCategory";
import { PharmacyBand } from "@/components/pharmacy/PharmacyBand";
import { HealthNeeds } from "@/components/pharmacy/HealthNeeds";
import { PopularMedicines } from "@/components/pharmacy/PopularMedicines";
import { getHomeData, getSellers } from "@/lib/api";
import { t } from "@/lib/messages";
import { placeholders } from "@/config/site";
import { getSiteInfo } from "@/lib/api/site-info";
import { commissionPercent } from "@/lib/company";
import { HeroCarousel } from "@/components/home/hero-carousel";
import { BestSellers } from "@/components/home/best-sellers";
import { TrustStrip } from "@/components/layout/trust-strip";
import { ProductCard } from "@/components/product/ProductCard";
import { FlashCountdown } from "@/components/countdown/FlashCountdown";
import { FlashBarText, FlashLivePill } from "@/components/countdown/FlashStatus";
import { FloatCard } from "@/components/ui/float-card";
import { Reveal } from "@/components/ui/reveal";
import { ButtonLink } from "@/components/ui/button";
import { MoneyPlaceholder } from "@/components/ui/money";
import { LiquidButton } from "@/components/ui/LiquidButton";

const sellerStepIcons: Icon[] = [SealCheck, Package, Truck, Money];

// shops and prices come from the API: rebuild the page in the background once a minute
export const revalidate = 60;

export default async function HomePage() {
  const [home, sellers, info] = await Promise.all([getHomeData(), getSellers(), getSiteInfo()]);

  return (
    <div className="container-page space-y-10 py-6">
      {/* a. Hero grid */}
      <div className="home-hero grid gap-4 lg:h-[36.25rem] lg:grid-cols-[2fr_1fr] xl:h-[40rem]">
        <div className="h-[35rem] md:h-[33.75rem] lg:h-full">
          <HeroCarousel banners={home.banners} />
        </div>
        <div className="grid gap-4 md:grid-cols-2 lg:h-full lg:grid-cols-1 lg:grid-rows-[18.75rem_minmax(0,1fr)]">
          <FloatCard seed="flash-card" className="h-[18.75rem] lg:h-full">
            <Link
              href="/flash-sale"
              className="group relative flex h-full flex-col justify-between overflow-hidden rounded-hero bg-gradient-to-br from-brand via-brand to-brand-hover p-6 text-white shadow-[0_18px_40px_-18px_var(--brand)]"
            >
              <span aria-hidden="true" className="pointer-events-none absolute -right-10 -top-10 size-44 rounded-full bg-white/15 blur-2xl" />
              <span aria-hidden="true" className="pointer-events-none absolute -bottom-16 -left-10 size-48 rounded-full bg-black/10 blur-2xl" />
              <div className="relative flex items-center justify-between">
                <span className="eyebrow flex items-center gap-1.5"><Lightning size="1rem" weight="fill" aria-hidden="true" />{t.hero.flashEyebrow}</span>
                <FlashLivePill endsAt={home.flashSale.endsAt} />
              </div>
              <div className="relative my-5"><FlashCountdown endsAt={home.flashSale.endsAt} size="lg" surface="onBrand" labels /></div>
              <LiquidButton asChild variant="light-on-orange" size="none" className="relative w-full justify-between rounded-full px-4 py-2.5 text-sm backdrop-blur">
                <span>
                  <FlashBarText endsAt={home.flashSale.endsAt} upToPercent={home.flashSale.upToPercent} />
                  <ArrowRight size="1.125rem" aria-hidden="true" />
                </span>
              </LiquidButton>
            </Link>
          </FloatCard>

          <FloatCard seed="seller-card" className="h-[20.25rem] md:h-[18.75rem] lg:h-full">
            <Link
              href="/sell"
              className="group relative flex h-full flex-col justify-between gap-3 overflow-hidden rounded-hero border border-line bg-gradient-to-br from-surface via-surface to-brand-soft p-6 shadow-[0_14px_34px_-20px_rgb(21_24_29/0.35)]"
            >
              <span aria-hidden="true" className="pointer-events-none absolute -right-12 -top-12 size-40 rounded-full bg-brand/10" />
              <span aria-hidden="true" className="pointer-events-none absolute -right-4 top-14 size-16 rounded-full border border-dashed border-brand/30" />
              <div className="relative flex items-center gap-3">
                <FeatureIcon icon={Storefront} />
                <span className="eyebrow text-brand">{t.hero.sellersEyebrow}</span>
              </div>
              <p className="relative line-clamp-3 font-display text-[1.375rem] font-extrabold leading-snug tracking-[-0.01em]">{t.hero.sellersCopy}</p>
              <ul className="relative space-y-2 text-[0.8125rem] text-muted lg:max-xl:hidden">
                {["Register with KYC", "Book the courier in one click", "Get paid after delivery"].map((perk) => (
                  <li key={perk} className="flex items-center gap-2">
                    <span className="flex size-5 items-center justify-center rounded-full bg-success-soft text-success"><Check size="0.75rem" weight="bold" aria-hidden="true" /></span>
                    {perk}
                  </li>
                ))}
              </ul>
              <LiquidButton asChild variant="primary" size="none" className="relative mt-auto w-full justify-between rounded-full px-4 py-2.5 text-sm">
                <span>
                  {t.hero.sellersCta}
                  <ArrowRight size="1.125rem" aria-hidden="true" />
                </span>
              </LiquidButton>
            </Link>
          </FloatCard>
        </div>
      </div>

      {/* b. Trust strip */}
      <Reveal><TrustStrip /></Reveal>

      {/* c. Shop by category */}
      {home.categories.length > 0 && <Reveal><ShopByCategory categories={home.categories} /></Reveal>}

      {/* c2. Freya Pharmacy */}
      <Reveal><PharmacyBand /></Reveal>
      <Reveal><HealthNeeds /></Reveal>
      <Reveal><PopularMedicines /></Reveal>

      {/* d. Flash sale band */}
      {/* nothing on sale: no empty band */}
      {home.flashProducts.length > 0 && <Reveal>
      <section aria-labelledby="flash-sale" className="rounded-hero bg-black/5 p-5 md:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 id="flash-sale" className="flex items-center gap-2 text-[1.75rem]"><Lightning size="1.75rem" weight="fill" className="text-brand" aria-hidden="true" /> {t.sections.flashSale}</h2>
            <span className="text-sm text-muted">{t.sections.flashEnding}</span>
            <FlashCountdown endsAt={home.flashSale.endsAt} size="sm" />
          </div>
          <ViewAllButton href="/flash-sale" label={t.sections.seeAllDeals} />
        </div>
        <div className="pc-row no-scrollbar">
          {home.flashProducts.map((p, i) => (
            <Reveal key={p.id} index={i} y={10} className="h-full"><ProductCard product={p} variant="flash" seller={sellers.find((s) => s.slug === p.sellerSlug)} /></Reveal>
          ))}
        </div>
      </section>
      </Reveal>}

      {/* e. Promo pair */}
      <Reveal>
      <div className={placeholders.freeDeliveryAmount ? "grid gap-4 md:grid-cols-2" : "grid gap-4"}>
        <FloatCard seed="promo-1111" className="h-full" tilt={3}>
        <div className="relative flex h-full min-h-[13.125rem] flex-col justify-between gap-4 overflow-hidden rounded-hero bg-gradient-to-br from-slate-deep to-slate p-8 text-white shadow-[0_18px_40px_-20px_rgb(21_24_29/0.6)] lg:block">
          <div className="relative z-10 lg:max-w-[48%]">
            <div className="eyebrow text-brand">{t.promo.dateEyebrow}</div>
            <h2 className="mt-2 text-3xl">{t.promo.dateTitle}</h2>
            <p className="mt-2 text-sm text-white/75">{placeholders.campaignDates && `${placeholders.campaignDates} · `}{t.promo.dateCopy}</p>
          </div>
          <div aria-hidden="true" className="pointer-events-none self-end font-display text-[4rem] font-extrabold leading-none text-brand lg:absolute lg:bottom-6 lg:right-6 lg:text-[4.5rem]">11.11</div>
        </div>
        </FloatCard>
        {placeholders.freeDeliveryAmount && (
          <FloatCard seed="promo-free" className="h-full" tilt={3}>
          <div className="flex h-full items-center justify-between gap-4 rounded-hero border border-line bg-gradient-to-br from-surface to-brand-soft p-8 shadow-[0_14px_34px_-20px_rgb(21_24_29/0.35)]">
            <div>
              <div className="eyebrow text-brand">{t.promo.freeEyebrow}</div>
              <h2 className="mt-2 text-2xl">Free delivery on orders over <MoneyPlaceholder label={placeholders.freeDeliveryAmount} /></h2>
              <p className="mt-2 text-sm text-muted">{t.promo.freeTitle}</p>
            </div>
            <span className="flex size-20 shrink-0 items-center justify-center rounded-full border-2 border-dashed border-brand text-brand" aria-hidden="true"><Truck size="2.125rem" weight="duotone" /></span>
          </div>
          </FloatCard>
        )}
      </div>
      </Reveal>

      {/* f. Best sellers */}
      <Reveal><BestSellers sellers={sellers} /></Reveal>

      {/* g. Seller banner */}
      <Reveal>
      <section aria-labelledby="seller-center" className="rounded-hero bg-slate p-6 text-white md:p-10">
        <div className="grid gap-6 lg:grid-cols-[1.2fr_2fr]">
          <div>
            <div className="eyebrow text-brand">{t.sellerBanner.eyebrow}</div>
            <h2 id="seller-center" className="mt-2 text-3xl">{t.sellerBanner.title}</h2>
            <p className="mt-3 text-sm leading-relaxed text-white/80">{t.sellerBanner.copy}</p>
            <div className="mt-5 flex flex-wrap items-center gap-4">
              <ButtonLink href="/sell">{t.sellerBanner.cta}</ButtonLink>
              <span className="text-sm text-white/70">{commissionPercent(info)}% commission on each sale · no monthly fee · weekly payout</span>
            </div>
          </div>
          <ol className="grid gap-3 sm:grid-cols-2">
            {t.sellerBanner.steps.map((s, i) => (
              <li key={s.title}>
                <FloatCard seed={s.title} className="h-full" tilt={5}>
                <div className="h-full rounded-card bg-white/8 p-4 ring-1 ring-white/5">
                <div className="flex items-center justify-between">
                  <FeatureIcon icon={sellerStepIcons[i] ?? SealCheck} />
                  <span className="font-display text-lg font-extrabold text-brand">{String(i + 1).padStart(2, "0")}</span>
                </div>
                <div className="mt-3 text-[0.9375rem] font-semibold">{s.title}</div>
                <p className="mt-1 text-[0.8125rem] text-white/75">{s.body}</p>
                </div>
                </FloatCard>
              </li>
            ))}
          </ol>
        </div>
      </section>
      </Reveal>
    </div>
  );
}
