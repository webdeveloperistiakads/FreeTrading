"use client";

import { useEffect, useState } from "react";
import { CaretLeft, CaretRight, Check } from "@/components/ui/icons";
import { ButtonLink } from "@/components/ui/button";
import { StatusChip } from "@/components/ui/primitives";
import { Money } from "@/components/ui/money";
import { Photo } from "@/components/ui/photo";
import { cn } from "@/lib/utils";
import type { Banner } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

const steps = [
  { label: "Confirmed by phone", at: "9 Nov, 10:12", done: true },
  { label: "Packed by seller", at: "9 Nov, 14:40", done: true },
  { label: "Handed to courier", at: "9 Nov, 18:05", done: true },
  { label: "Out for delivery", at: "Today", current: true },
  { label: "Delivered", at: "" },
];

function TrackerCard() {
  return (
    <div className="relative mx-auto w-full max-w-[300px]">
      <div className="absolute inset-0 translate-x-3 translate-y-3 rotate-2 rounded-card bg-brand" aria-hidden="true" />
      <div className="relative rounded-card bg-surface p-4 text-ink shadow-float">
        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="text-[11px] text-muted">Order FT-261109-0042</div>
            <div className="text-sm font-bold">Out for delivery</div>
          </div>
          <StatusChip tone="brand">via Pathao</StatusChip>
        </div>
        <ol className="mt-3 space-y-2.5">
          {steps.map((s) => (
            <li key={s.label} className="flex items-center gap-2.5 text-xs">
              <span className={cn("flex size-4 items-center justify-center rounded-full border-2", s.done ? "border-brand bg-brand text-white" : s.current ? "border-brand ring-2 ring-brand/25" : "border-line")}>
                {s.done && <Check size={10} weight="bold" />}
              </span>
              <span className={cn("flex-1 font-medium", !s.done && !s.current && "text-muted")}>{s.label}</span>
              <span className="text-muted">{s.at}</span>
            </li>
          ))}
        </ol>
        <div className="mt-3 flex items-center justify-between rounded-lg bg-brand-soft px-3 py-2 text-xs">
          <span className="text-muted">Pay the rider in cash</span>
          <Money amount={1350} className="font-bold text-brand" />
        </div>
      </div>
    </div>
  );
}

export function HeroCarousel({ banners }: { banners: Banner[] }) {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused || banners.length < 2) return;
    const id = setInterval(() => setI((n) => (n + 1) % banners.length), 6000);
    return () => clearInterval(id);
  }, [paused, banners.length]);

  const b = banners[i];
  if (!b) return null;

  return (
    <section
      aria-roledescription="carousel"
      aria-label="Featured"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      className="relative overflow-hidden rounded-hero bg-slate p-6 text-white md:p-10"
    >
      {b.image && (
        <>
          <Photo key={b.id} src={b.image} alt="" label="" sizes="900px" priority={i === 0} className="absolute inset-0 bg-transparent" />
          <span aria-hidden="true" className="absolute inset-0 bg-overlay/70" />
        </>
      )}
      <div className="relative grid items-center gap-8 md:grid-cols-[1.25fr_1fr]" role="group" aria-roledescription="slide" aria-label={`${i + 1} of ${banners.length}`}>
        <div>
          <span className="inline-block rounded-full bg-white/12 px-3 py-1 text-xs font-semibold">{b.pill}</span>
          <h1 className="mt-4">
            <span className="block">{b.headline}</span>
            <span className="block text-brand">{b.accent}</span>
          </h1>
          <p className="mt-4 max-w-md text-[15px] leading-relaxed text-white/80">{b.copy}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <ButtonLink href={b.primaryCta.href} size="lg">{b.primaryCta.label} →</ButtonLink>
            {b.secondaryCta && <ButtonLink href={b.secondaryCta.href} variant="outlineLight" size="lg">{b.secondaryCta.label}</ButtonLink>}
          </div>
        </div>
        <div className="hidden md:block"><TrackerCard /></div>
      </div>
      <div className="relative mt-6 flex items-center justify-between gap-3">
        <div className="flex gap-2" role="tablist" aria-label="Choose slide">
          {banners.map((x, n) => (
            <LiquidButton
              key={x.id}
              variant="icon"
              size="none"
              role="tab"
              aria-selected={n === i}
              aria-label={`Slide ${n + 1}`}
              onClick={() => setI(n)}
              className={cn("h-2 border-0 p-0 [--water:#fff]", n === i ? "w-6 [--base:var(--brand)]" : "w-2 [--base:rgb(255_255_255/0.4)]")}
            />
          ))}
        </div>
        <div className="flex gap-2">
          <LiquidButton variant="icon" size="none" aria-label="Previous slide" onClick={() => setI((n) => (n - 1 + banners.length) % banners.length)} className="size-9 [--base:rgb(255_255_255/0.12)] [--edge:rgb(255_255_255/0.3)] [--text:#fff]">
            <CaretLeft size={18} weight="bold" aria-hidden="true" />
          </LiquidButton>
          <LiquidButton variant="icon" size="none" aria-label="Next slide" onClick={() => setI((n) => (n + 1) % banners.length)} className="size-9 [--base:rgb(255_255_255/0.12)] [--edge:rgb(255_255_255/0.3)] [--text:#fff]">
            <CaretRight size={18} weight="bold" aria-hidden="true" />
          </LiquidButton>
        </div>
      </div>
    </section>
  );
}
