import { Link } from "next-view-transitions";
import { ArrowRight, Check, FeatureIcon, Lightning, Money, Package, SealCheck, Storefront, Truck, type Icon } from "@/components/ui/icons";
import { CategoryPhoto } from "@/components/ui/category-photo";
import { getHomeData, getSellers } from "@/lib/api";
import { t } from "@/lib/messages";
import { placeholders } from "@/config/site";
import { HeroCarousel } from "@/components/home/hero-carousel";
import { BestSellers } from "@/components/home/best-sellers";
import { TrustStrip } from "@/components/layout/trust-strip";
import { ProductCard } from "@/components/product/product-card";
import { Countdown } from "@/components/ui/countdown";
import { FloatCard } from "@/components/ui/float-card";
import { Reveal } from "@/components/ui/reveal";
import { ButtonLink } from "@/components/ui/button";
import { MoneyPlaceholder } from "@/components/ui/money";
import { LiquidButton } from "@/components/ui/LiquidButton";

const sellerStepIcons: Icon[] = [SealCheck, Package, Truck, Money];

export default async function HomePage() {
  const [home, sellers] = await Promise.all([getHomeData(), getSellers()]);

  return (
    <div className="container-page space-y-10 py-6">
      {/* a. Hero grid */}
      <div className="home-hero grid gap-4 lg:h-[580px] lg:grid-cols-[2fr_1fr] xl:h-[640px]">
        <div className="h-[560px] md:h-[540px] lg:h-full">
          <HeroCarousel banners={home.banners} />
        </div>
        <div className="grid gap-4 md:grid-cols-2 lg:h-full lg:grid-cols-1 lg:grid-rows-[300px_minmax(0,1fr)]">
          <FloatCard seed="flash-card" className="h-[300px] lg:h-full">
            <Link
              href="/flash-sale"
              className="group relative flex h-full flex-col justify-between overflow-hidden rounded-hero bg-gradient-to-br from-brand via-brand to-brand-hover p-6 text-white shadow-[0_18px_40px_-18px_var(--brand)]"
            >
              <span aria-hidden="true" className="pointer-events-none absolute -right-10 -top-10 size-44 rounded-full bg-white/15 blur-2xl" />
              <span aria-hidden="true" className="pointer-events-none absolute -bottom-16 -left-10 size-48 rounded-full bg-black/10 blur-2xl" />
              <div className="relative flex items-center justify-between">
                <span className="eyebrow flex items-center gap-1.5"><Lightning size={16} weight="fill" aria-hidden="true" />{t.hero.flashEyebrow}</span>
                <span className="flex items-center gap-1.5 rounded-full bg-black/20 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider backdrop-blur">
                  <span className="size-2 rounded-full bg-white" />
                  Live
                </span>
              </div>
              <div className="relative my-5"><Countdown endsAt={home.flashSale.endsAt} size="lg" surface="onBrand" labels /></div>
              <LiquidButton asChild variant="light-on-orange" size="none" className="relative w-full justify-between rounded-full px-4 py-2.5 text-sm backdrop-blur">
                <span>
                  <span>Up to {home.flashSale.upToPercent}% off · limited stock</span>
                  <ArrowRight size={18} aria-hidden="true" />
                </span>
              </LiquidButton>
            </Link>
          </FloatCard>

          <FloatCard seed="seller-card" className="h-[324px] md:h-[300px] lg:h-full">
            <Link
              href="/coming-soon"
              className="group relative flex h-full flex-col justify-between gap-3 overflow-hidden rounded-hero border border-line bg-gradient-to-br from-surface via-surface to-brand-soft p-6 shadow-[0_14px_34px_-20px_rgb(21_24_29/0.35)]"
            >
              <span aria-hidden="true" className="pointer-events-none absolute -right-12 -top-12 size-40 rounded-full bg-brand/10" />
              <span aria-hidden="true" className="pointer-events-none absolute -right-4 top-14 size-16 rounded-full border border-dashed border-brand/30" />
              <div className="relative flex items-center gap-3">
                <FeatureIcon icon={Storefront} />
                <span className="eyebrow text-brand">{t.hero.sellersEyebrow}</span>
              </div>
              <p className="relative line-clamp-3 font-display text-[22px] font-extrabold leading-snug tracking-[-0.01em]">{t.hero.sellersCopy}</p>
              <ul className="relative space-y-2 text-[13px] text-muted lg:max-xl:hidden">
                {["Register with KYC", "Book the courier in one click", "Get paid after delivery"].map((perk) => (
                  <li key={perk} className="flex items-center gap-2">
                    <span className="flex size-5 items-center justify-center rounded-full bg-success-soft text-success"><Check size={12} weight="bold" aria-hidden="true" /></span>
                    {perk}
                  </li>
                ))}
              </ul>
              <LiquidButton asChild variant="primary" size="none" className="relative mt-auto w-full justify-between rounded-full px-4 py-2.5 text-sm">
                <span>
                  {t.hero.sellersCta}
                  <ArrowRight size={18} aria-hidden="true" />
                </span>
              </LiquidButton>
            </Link>
          </FloatCard>
        </div>
      </div>

      {/* b. Trust strip */}
      <Reveal><TrustStrip /></Reveal>

      {/* c. Shop by category */}
      <Reveal>
      <section aria-labelledby="shop-by-category" className="space-y-4">
        <div className="flex items-end justify-between">
          <h2 id="shop-by-category" className="text-[28px]">{t.sections.shopByCategory}</h2>
          <Link href="/categories" className="text-sm font-semibold text-brand hover:underline">{t.sections.allCategoriesLink} →</Link>
        </div>
        <ul className="grid grid-cols-3 gap-3 md:grid-cols-4 lg:grid-cols-8">
          {home.categories.map((c, i) => (
            <li key={c.slug}>
              <Reveal index={i} y={10}>
              <FloatCard seed={c.slug} tilt={8}>
              <Link href={`/c/${c.slug}`} className="flex flex-col items-center gap-2 rounded-card p-2 text-center hover:bg-surface">
                <CategoryPhoto category={c} className="size-16" />
                <span className="text-[15px] font-semibold leading-tight">{c.name}</span>
                <span className="text-[11px] text-muted">{c.productCount} products</span>
              </Link>
              </FloatCard>
              </Reveal>
            </li>
          ))}
        </ul>
      </section>
      </Reveal>

      {/* d. Flash sale band */}
      <Reveal>
      <section aria-labelledby="flash-sale" className="rounded-hero bg-black/5 p-5 md:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 id="flash-sale" className="flex items-center gap-2 text-[28px]"><Lightning size={28} weight="fill" className="text-brand" aria-hidden="true" /> {t.sections.flashSale}</h2>
            <span className="text-sm text-muted">{t.sections.flashEnding}</span>
            <Countdown endsAt={home.flashSale.endsAt} size="sm" />
          </div>
          <ButtonLink href="/flash-sale" variant="outline" size="sm">{t.sections.seeAllDeals}</ButtonLink>
        </div>
        <div className="no-scrollbar -mx-1 flex gap-3 overflow-x-auto px-1 pb-1 lg:grid lg:grid-cols-6 lg:overflow-visible">
          {home.flashProducts.map((p, i) => (
            <Reveal key={p.id} index={i} y={10} className="w-44 shrink-0 lg:w-auto"><ProductCard product={p} variant="flash" seller={sellers.find((s) => s.slug === p.sellerSlug)} /></Reveal>
          ))}
        </div>
      </section>
      </Reveal>

      {/* e. Promo pair */}
      <Reveal>
      <div className="grid gap-4 md:grid-cols-2">
        <FloatCard seed="promo-1111" className="h-full" tilt={3}>
        <div className="relative flex h-full min-h-[210px] flex-col justify-between gap-4 overflow-hidden rounded-hero bg-gradient-to-br from-slate-deep to-slate p-8 text-white shadow-[0_18px_40px_-20px_rgb(21_24_29/0.6)] lg:block">
          <div className="relative z-10 lg:max-w-[48%]">
            <div className="eyebrow text-brand">{t.promo.dateEyebrow}</div>
            <h2 className="mt-2 text-3xl">{t.promo.dateTitle}</h2>
            <p className="mt-2 text-sm text-white/75">{placeholders.campaignDates} · {t.promo.dateCopy}</p>
          </div>
          <div aria-hidden="true" className="pointer-events-none self-end font-display text-[64px] font-extrabold leading-none text-brand lg:absolute lg:bottom-6 lg:right-6 lg:text-[72px]">11.11</div>
        </div>
        </FloatCard>
        <FloatCard seed="promo-free" className="h-full" tilt={3}>
        <div className="flex h-full items-center justify-between gap-4 rounded-hero border border-line bg-gradient-to-br from-surface to-brand-soft p-8 shadow-[0_14px_34px_-20px_rgb(21_24_29/0.35)]">
          <div>
            <div className="eyebrow text-brand">{t.promo.freeEyebrow}</div>
            <h2 className="mt-2 text-2xl">Free delivery on orders over <MoneyPlaceholder label={placeholders.freeDeliveryAmount} /></h2>
            <p className="mt-2 text-sm text-muted">{t.promo.freeTitle}</p>
          </div>
          <span className="flex size-20 shrink-0 items-center justify-center rounded-full border-2 border-dashed border-brand text-brand" aria-hidden="true"><Truck size={34} weight="duotone" /></span>
        </div>
        </FloatCard>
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
              <ButtonLink href="/coming-soon">{t.sellerBanner.cta}</ButtonLink>
              <span className="text-sm text-white/70">Plans from {placeholders.planPrice}/month</span>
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
                <div className="mt-3 text-[15px] font-semibold">{s.title}</div>
                <p className="mt-1 text-[13px] text-white/75">{s.body}</p>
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
