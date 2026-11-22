"use client";

import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { placeOrder } from "@/lib/api";
import { BD_PHONE } from "@/lib/pricing";
import { site } from "@/config/site";
import { formatMoney } from "@/lib/format";
import { Money } from "@/components/ui/money";
import { Button } from "@/components/ui/button";
import { Countdown } from "@/components/ui/countdown";
import { Photo } from "@/components/ui/photo";
import { Accordion, Modal } from "@/components/ui/overlays";
import { QuantityStepper, RadioCard } from "@/components/ui/primitives";
import { ArrowRight, Check, FeatureIcon, Money as MoneyIcon, Play, SealCheck, ArrowCounterClockwise, Star, Lightning, ShieldCheck, Truck, Phone, CheckCircle } from "@/components/ui/icons";
import type { LandingPage, Order, Product } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

const schema = z.object({
  name: z.string().trim().min(2, "Enter your name"),
  phone: z.string().regex(BD_PHONE, "Enter a valid mobile number, like 01712345678"),
  address: z.string().trim().min(8, "Enter your house, road, area, thana and district"),
});
type Values = z.infer<typeof schema>;

const CASE_ID = "p19"; // silicone earbud case used for the upsell

export function LandingView({ page, product, endsAt }: { page: LandingPage; product: Product; endsAt: string }) {
  const [area, setArea] = useState<"dhaka" | "outside">("dhaka");
  const [qty, setQty] = useState(1);
  const [upsell, setUpsell] = useState(false);
  const [video, setVideo] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [done, setDone] = useState<Order[] | null>(null);
  const [scrolled, setScrolled] = useState(false); // the Order now pulse stops once the visitor scrolls
  useEffect(() => {
    const onScroll = () => setScrolled(true);
    window.addEventListener("scroll", onScroll, { once: true, passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema) });

  const delivery = area === "dhaka" ? site.deliveryFee.dhaka : site.deliveryFee.outside;
  const subtotal = product.price * qty + (upsell ? page.upsell.price : 0);
  const total = subtotal + delivery;
  const off = product.oldPrice ? Math.round(((product.oldPrice - product.price) / product.oldPrice) * 100) : 0;
  const trust = [[MoneyIcon, "Cash on delivery"], [SealCheck, "Verified seller"], [ArrowCounterClockwise, `${product.returnDays}-day return`]] as const;
  const featureIcons = [ShieldCheck, Lightning, Truck, Phone];

  const onSubmit = handleSubmit(async (v) => {
    setPlacing(true);
    const orders = await placeOrder({
      ...v,
      district: area === "dhaka" ? "Dhaka" : "Chattogram",
      area: "Landing page order",
      lines: [{ productId: product.id, qty }, ...(upsell ? [{ productId: CASE_ID, qty: 1 }] : [])],
      priceOverrides: upsell ? { [CASE_ID]: page.upsell.price } : undefined,
    });
    setPlacing(false);
    setDone(orders);
  });

  if (done) {
    return (
      <div className="mx-auto max-w-md space-y-5 rounded-hero bg-surface p-8 text-center">
        <span className="mx-auto flex size-16 items-center justify-center rounded-full bg-success-soft text-success"><CheckCircle size={40} weight="fill" aria-hidden="true" /></span>
        <h2 className="text-[26px]">Order confirmed</h2>
        <p className="text-muted">Order {done.map((o) => o.id).join(", ")}. Pay the rider <Money amount={done.reduce((s, o) => s + o.codAmount, 0)} className="font-bold text-brand" /> in cash when it arrives. We will confirm by phone or OTP.</p>
        <Button onClick={() => setDone(null)} variant="outline">Back to the page</Button>
      </div>
    );
  }

  const input = "mt-1 w-full rounded-control border bg-surface px-3 py-3 text-sm";
  return (
    <>
      <section className="bg-slate text-white">
        <div className="mx-auto grid max-w-5xl items-center gap-8 px-4 py-10 md:grid-cols-2 md:py-14">
          <div className="hero-rise relative mx-auto w-full max-w-sm">
            <Photo src={page.heroImage} alt={product.title} label={product.title} priority sizes="400px" className="aspect-square rounded-hero" />
            <span className="absolute left-3 top-3 rounded-full bg-brand px-3 py-1 text-sm font-bold">{off}% off</span>
          </div>
          <div className="hero-rise" style={{ animationDelay: "80ms" }}>
            <h1 className="text-[34px] md:text-[44px]">{page.headline} <span className="text-brand">— {page.accent}</span></h1>
            <p className="mt-3 text-white/80">{page.subcopy}</p>
            <div className="mt-5 flex items-baseline gap-3">
              <Money amount={product.price} className="text-4xl font-extrabold" />
              {product.oldPrice && <Money amount={product.oldPrice} className="text-lg text-white/60 line-through" />}
            </div>
            <p className="mt-4 flex flex-wrap items-center gap-2 text-sm font-semibold">Offer ends in <Countdown endsAt={endsAt} size="sm" surface="onBrand" /></p>
            <LiquidButton asChild variant="primary" size="none" className={`mt-6 h-14 w-full gap-2 text-lg font-bold md:w-auto md:px-10 ${scrolled ? "" : "attention-pulse"}`}>
              <a href="#order">Order now <ArrowRight size={22} aria-hidden="true" /></a>
            </LiquidButton>
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-5xl space-y-12 px-4 py-10">
        <ul className="grid grid-cols-3 gap-3">
          {trust.map(([I, label]) => (
            <li key={label} className="flex flex-col items-center gap-2 rounded-card bg-surface p-4 text-center text-[13px] font-semibold md:flex-row md:text-left md:text-sm"><FeatureIcon icon={I} />{label}</li>
          ))}
        </ul>

        <section aria-labelledby="why" className="space-y-5">
          <h2 id="why" className="text-[28px]">Why these earbuds?</h2>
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
          <h2 id="video" className="text-[28px]">Watch it in 30 seconds</h2>
          <LiquidButton type="button" variant="icon" bare size="none" onClick={() => setVideo(true)} aria-label="Play video" className="relative block w-full overflow-hidden rounded-hero border-0 p-0">
            <Photo src={page.posterImage} alt="" label="Video" sizes="900px" className="aspect-video" />
            <span className="absolute inset-0 flex items-center justify-center bg-overlay/35"><span className="flex size-20 items-center justify-center rounded-full bg-brand text-white"><Play size={34} weight="fill" aria-hidden="true" /></span></span>
          </LiquidButton>
          <Modal open={video} onOpenChange={setVideo} title="Product video"><Photo src={page.posterImage} alt="" label="Video" className="aspect-video rounded-card" /><p className="mt-3 text-sm text-muted">The product video will be added here.</p></Modal>
        </section>

        <section aria-labelledby="buyers" className="space-y-4">
          <h2 id="buyers" className="flex items-center gap-2 text-[28px]">What buyers say <span className="flex items-center gap-1 text-lg"><Star size={22} weight="fill" className="text-star" aria-hidden="true" />{product.rating} ({product.reviewCount})</span></h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {page.reviews.map((r) => (
              <figure key={r.author} className="rounded-card bg-surface p-5">
                <div className="flex" role="img" aria-label={`${r.rating} out of 5 stars`}>{[1, 2, 3, 4, 5].map((i) => <Star key={i} size={16} weight="fill" className="text-star" aria-hidden="true" />)}</div>
                <blockquote className="mt-2 text-sm">{r.text}</blockquote>
                <figcaption className="mt-3 text-[13px] font-semibold">{r.author}, {r.area}</figcaption>
                <span className="mt-2 inline-flex items-center gap-1 rounded-full bg-success-soft px-2.5 py-1 text-[11px] font-semibold text-success"><Check size={12} weight="bold" aria-hidden="true" />Review from a delivered order</span>
              </figure>
            ))}
          </div>
        </section>

        <section id="order" aria-labelledby="order-title" className="scroll-mt-4 rounded-hero border-2 border-brand bg-surface p-5 md:p-8">
          <h2 id="order-title" className="text-[26px]">Enter your details to order</h2>
          <p className="mt-1 text-sm text-muted">No advance payment needed</p>
          <form onSubmit={onSubmit} noValidate className="mt-5 space-y-4">
            <label className="block text-sm font-medium">Your name<input {...register("name")} autoComplete="name" placeholder="e.g. Rafiq Hasan" className={`${input} ${errors.name ? "border-danger" : "border-line"}`} />{errors.name && <span role="alert" className="mt-1 block text-xs font-normal text-danger">{errors.name.message}</span>}</label>
            <label className="block text-sm font-medium">Mobile number<input {...register("phone")} inputMode="tel" autoComplete="tel" placeholder="01XXXXXXXXX" className={`${input} ${errors.phone ? "border-danger" : "border-line"}`} />{errors.phone && <span role="alert" className="mt-1 block text-xs font-normal text-danger">{errors.phone.message}</span>}</label>
            <label className="block text-sm font-medium">Full address<textarea {...register("address")} rows={2} autoComplete="street-address" placeholder="House, road, area, thana, district" className={`${input} ${errors.address ? "border-danger" : "border-line"}`} />{errors.address && <span role="alert" className="mt-1 block text-xs font-normal text-danger">{errors.address.message}</span>}</label>
            <div role="radiogroup" aria-label="Delivery area" className="grid gap-3 sm:grid-cols-2">
              <RadioCard selected={area === "dhaka"} onSelect={() => setArea("dhaka")} title="Inside Dhaka" description={`Delivery ${formatMoney(site.deliveryFee.dhaka)}`} />
              <RadioCard selected={area === "outside"} onSelect={() => setArea("outside")} title="Outside Dhaka" description={`Delivery ${formatMoney(site.deliveryFee.outside)}`} />
            </div>
            <div className="flex items-center justify-between"><span className="text-sm font-medium">Quantity</span><QuantityStepper value={qty} onChange={setQty} max={10} /></div>
            <label className="flex cursor-pointer items-start gap-3 rounded-card border-2 border-dashed border-brand/50 p-4 text-sm">
              <input type="checkbox" checked={upsell} onChange={(e) => setUpsell(e.target.checked)} className="mt-1 size-4 accent-brand" />
              <span><b>{page.upsell.title} for only <Money amount={page.upsell.price} /></b><br /><span className="text-muted"><Money amount={page.upsell.oldPrice} /> if bought separately</span></span>
            </label>
            <dl className="space-y-1.5 rounded-card bg-page p-4 text-sm">
              <div className="flex justify-between"><dt className="text-muted">Product price</dt><dd><Money amount={subtotal} /></dd></div>
              <div className="flex justify-between"><dt className="text-muted">Delivery charge</dt><dd><Money amount={delivery} /></dd></div>
              <div className="flex justify-between border-t border-line pt-2 text-base font-bold"><dt>Total (pay on delivery)</dt><dd><Money amount={total} className="text-brand" /></dd></div>
            </dl>
            <Button type="submit" size="lg" className="h-14 w-full text-lg" loading={placing}>Confirm order</Button>
            <p className="text-center text-[13px] text-muted">We&apos;ll confirm your order by phone or OTP. It&apos;s handed to the courier within 48 hours.</p>
          </form>
        </section>

        <section aria-labelledby="faq" className="space-y-4">
          <h2 id="faq" className="text-[28px]">Common questions</h2>
          <Accordion items={page.faq.map((f) => ({ q: f.q, a: f.a }))} />
        </section>
      </div>
    </>
  );
}
