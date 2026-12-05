"use client";

import { useEffect, useState } from "react";
import { LandingOrderForm } from "@/components/landing/landing-order-form";
import { Money } from "@/components/ui/money";
import { FlashCountdown } from "@/components/countdown/FlashCountdown";
import { Photo } from "@/components/ui/photo";
import { Accordion, Modal } from "@/components/ui/overlays";
import { ArrowRight, Check, FeatureIcon, Money as MoneyIcon, Play, SealCheck, ArrowCounterClockwise, Star, Lightning, ShieldCheck, Truck, Phone } from "@/components/ui/icons";
import type { LandingPage, Product } from "@/types";
import type { ReviewPage } from "@/lib/api/engagement";
import { LiquidButton } from "@/components/ui/LiquidButton";

export function LandingView({ page, product, extra, endsAt, reviews }: { page: LandingPage; product: Product; extra: Product | null; endsAt: string; reviews: ReviewPage }) {
  const [video, setVideo] = useState(false);
  const [scrolled, setScrolled] = useState(false); // the Order now pulse stops once the visitor scrolls
  useEffect(() => {
    const onScroll = () => setScrolled(true);
    window.addEventListener("scroll", onScroll, { once: true, passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  const off = product.oldPrice ? Math.round(((product.oldPrice - product.price) / product.oldPrice) * 100) : 0;
  const trust = [[MoneyIcon, "Cash on delivery"], [SealCheck, "Verified seller"], [ArrowCounterClockwise, `${product.returnDays}-day return`]] as const;
  const featureIcons = [ShieldCheck, Lightning, Truck, Phone];

  return (
    <>
      <section className="bg-slate text-white">
        <div className="mx-auto grid max-w-5xl items-center gap-8 px-4 py-10 md:grid-cols-2 md:py-14">
          <div className="hero-rise relative mx-auto w-full max-w-sm">
            <Photo src={page.heroImage} alt={product.title} priority sizes="400px" className="aspect-square rounded-hero" />
            <span className="absolute left-3 top-3 rounded-full bg-brand px-3 py-1 text-sm font-bold">{off}% off</span>
          </div>
          <div className="hero-rise" style={{ animationDelay: "80ms" }}>
            <h1 className="text-[2.125rem] md:text-[2.75rem]">{page.headline} <span className="text-brand">— {page.accent}</span></h1>
            <p className="mt-3 text-white/80">{page.subcopy}</p>
            <div className="mt-5 flex items-baseline gap-3">
              <Money amount={product.price} className="text-4xl font-extrabold" />
              {product.oldPrice && <Money amount={product.oldPrice} className="text-lg text-white/60 line-through" />}
            </div>
            <p className="mt-4 flex flex-wrap items-center gap-2 text-sm font-semibold">Offer ends in <FlashCountdown endsAt={endsAt} size="sm" surface="onBrand" /></p>
            <LiquidButton asChild variant="primary" size="none" className={`mt-6 h-14 w-full gap-2 text-lg font-bold md:w-auto md:px-10 ${scrolled ? "" : "attention-pulse"}`}>
              <a href="#order">Order now <ArrowRight size="1.375rem" aria-hidden="true" /></a>
            </LiquidButton>
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-5xl space-y-12 px-4 py-10">
        <ul className="grid grid-cols-3 gap-3">
          {trust.map(([I, label]) => (
            <li key={label} className="flex flex-col items-center gap-2 rounded-card bg-surface p-4 text-center text-[0.8125rem] font-semibold md:flex-row md:text-left md:text-sm"><FeatureIcon icon={I} />{label}</li>
          ))}
        </ul>

        <section aria-labelledby="why" className="space-y-5">
          <h2 id="why" className="text-[1.75rem]">Why these earbuds?</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {page.features.map((f, i) => (
              <div key={f.title} className="flex gap-4 rounded-card bg-surface p-5">
                <FeatureIcon icon={featureIcons[i] ?? ShieldCheck} />
                <div><h3>{f.title}</h3><p className="mt-1 text-sm text-muted">{f.body}</p></div>
              </div>
            ))}
          </div>
        </section>

        <section aria-labelledby="video" className="space-y-4">
          <h2 id="video" className="text-[1.75rem]">Watch it in 30 seconds</h2>
          <LiquidButton type="button" variant="icon" bare size="none" onClick={() => setVideo(true)} aria-label="Play video" className="relative block w-full overflow-hidden rounded-hero border-0 p-0">
            <Photo src={page.posterImage} alt="" sizes="900px" className="aspect-video" />
            <span className="absolute inset-0 flex items-center justify-center bg-overlay/35"><span className="flex size-20 items-center justify-center rounded-full bg-brand text-white"><Play size="2.125rem" weight="fill" aria-hidden="true" /></span></span>
          </LiquidButton>
          <Modal open={video} onOpenChange={setVideo} title="Product video"><Photo src={page.posterImage} alt="" className="aspect-video rounded-card" /><p className="mt-3 text-sm text-muted">The product video will be added here.</p></Modal>
        </section>

        {reviews.summary.count > 0 && (
          <section aria-labelledby="buyers" className="space-y-4">
            <h2 id="buyers" className="flex items-center gap-2 text-[1.75rem]">What buyers say <span className="flex items-center gap-1 text-lg"><Star size="1.375rem" weight="fill" className="text-star" aria-hidden="true" />{reviews.summary.average} ({reviews.summary.count})</span></h2>
            <div className="grid gap-4 sm:grid-cols-2">
              {reviews.items.slice(0, 4).map((r) => (
                <figure key={r.id} className="rounded-card bg-surface p-5">
                  <div className="flex" role="img" aria-label={`${r.rating} out of 5 stars`}>{[1, 2, 3, 4, 5].map((i) => <Star key={i} size="1rem" weight={i <= r.rating ? "fill" : "regular"} className="text-star" aria-hidden="true" />)}</div>
                  <blockquote className="mt-2 text-sm">{r.body || r.title}</blockquote>
                  <figcaption className="mt-3 text-[0.8125rem] font-semibold">{r.author}</figcaption>
                  <span className="mt-2 inline-flex items-center gap-1 rounded-full bg-success-soft px-2.5 py-1 text-[0.6875rem] font-semibold text-success"><Check size="0.75rem" weight="bold" aria-hidden="true" />Review from a delivered order</span>
                </figure>
              ))}
            </div>
          </section>
        )}

        <section id="order" aria-labelledby="order-title" className="scroll-mt-4 rounded-hero border-2 border-brand bg-surface p-5 md:p-8">
          <h2 id="order-title" className="text-[1.625rem]">Enter your details to order</h2>
          <p className="mt-1 text-sm text-muted">No advance payment needed</p>
          <LandingOrderForm product={product} extra={extra} extraTitle={page.upsell.title} />
        </section>

        <section aria-labelledby="faq" className="space-y-4">
          <h2 id="faq" className="text-[1.75rem]">Common questions</h2>
          <Accordion items={page.faq.map((f) => ({ q: f.q, a: f.a }))} />
        </section>
      </div>
    </>
  );
}
