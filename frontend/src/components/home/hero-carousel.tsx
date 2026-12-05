"use client";

import { useEffect, useState } from "react";
import { CaretLeft, CaretRight, Check } from "@/components/ui/icons";
import { ButtonLink } from "@/components/ui/button";
import { StatusChip } from "@/components/ui/primitives";
import { Money } from "@/components/ui/money";
import { Photo } from "@/components/ui/photo";
import { cn } from "@/lib/utils";
import type { Banner } from "@/types";
import { DEFAULT_HERO, DEFAULT_HERO_PHOTO } from "@/config/default-hero";
import { LiquidButton } from "@/components/ui/LiquidButton";

const steps = [
  { label: "Confirmed by phone", at: "9 Nov, 10:12", done: true },
  { label: "Packed by seller", at: "9 Nov, 14:40", done: true },
  { label: "Handed to courier", at: "9 Nov, 18:05", done: true },
  { label: "Out for delivery", at: "Today", current: true },
  { label: "Delivered", at: "" },
];

function TrackerCard() {
  // Fixed size and fixed spot: it is the same on every slide and never pushes the text.
  return (
    <div className="pointer-events-none absolute right-6 top-1/2 z-10 hidden h-[18.75rem] w-[18.75rem] -translate-y-1/2 md:block lg:right-8 lg:w-[15rem] xl:right-10 xl:w-[17.5rem]" aria-hidden="true">
      <div className="absolute inset-0 translate-x-3 translate-y-3 rotate-2 rounded-card bg-brand" />
      <div className="relative flex h-full flex-col justify-between rounded-card bg-surface p-4 text-ink shadow-float">
        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="text-[0.6875rem] text-muted">Order FT-261109-0042</div>
            <div className="text-sm font-bold">Out for delivery</div>
          </div>
          <StatusChip tone="brand">via Pathao</StatusChip>
        </div>
        <ol className="space-y-2.5">
          {steps.map((s) => (
            <li key={s.label} className="flex items-center gap-2.5 text-xs">
              <span className={cn("flex size-4 shrink-0 items-center justify-center rounded-full border-2", s.done ? "border-brand bg-brand text-white" : s.current ? "border-brand ring-2 ring-brand/25" : "border-line")}>
                {s.done && <Check size="0.625rem" weight="bold" />}
              </span>
              <span className={cn("flex-1 truncate font-medium", !s.done && !s.current && "text-muted")}>{s.label}</span>
              <span className="text-muted lg:max-xl:hidden">{s.at}</span>
            </li>
          ))}
        </ol>
        <div className="flex items-center justify-between rounded-lg bg-brand-soft px-3 py-2 text-xs">
          <span className="text-muted">Pay the rider in cash</span>
          <Money amount={1350} className="font-bold text-brand" />
        </div>
      </div>
    </div>
  );
}

const SLIDE_MS = 5500;

/**
 * The hero frame has a FIXED size set by its parent grid row (see the home page). Every slide is stacked on top of the
 * others (absolute, inset 0) and only fades, so no slide can change the height of the box. The photo fills the frame
 * and its slow zoom happens inside the clipped frame. With no banners (none set, or the backend did not answer) it
 * shows the built-in one: the frame is never empty.
 */
export function HeroCarousel({ banners }: { banners: Banner[] }) {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    setReduced(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }, []);
  const slides = banners.length > 0 ? banners : [DEFAULT_HERO];
  const count = slides.length;
  // the list can get shorter while the page is open (a banner ran out): stay on a slide that exists
  const shown = i % count;
  const next = () => setI((n) => (n + 1) % count);
  const prev = () => setI((n) => (n - 1 + count) % count);

  return (
    <section
      aria-roledescription="carousel"
      aria-label="Featured"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      className="relative isolate h-full overflow-hidden rounded-[1.5rem] bg-slate text-white"
    >
      {slides.map((b, n) => {
        const active = n === shown;
        const Headline = n === 0 ? "h1" : "p";
        return (
          <div
            key={b.id}
            role="group"
            aria-roledescription="slide"
            aria-label={`${n + 1} of ${count}`}
            aria-hidden={!active}
            inert={!active}
            data-slide={n}
            data-active={active}
            className={cn("absolute inset-0 transition-opacity duration-500 ease-out", active ? "z-[1] opacity-100" : "pointer-events-none opacity-0")}
          >
            <div className={cn("absolute inset-0 transition-transform duration-[6000ms] ease-out", active ? "scale-[1.06]" : "scale-100")}>
              <Photo src={b.image || DEFAULT_HERO_PHOTO} alt="" sizes="(min-width: 1024px) 66vw, 100vw" priority={n === 0} className="absolute inset-0 size-full bg-transparent" />
            </div>
            <span aria-hidden="true" className="absolute inset-0 bg-overlay/70" />
            <div className="relative flex h-full w-full flex-col p-6 pb-[5.5rem] md:w-[54%] md:p-12 md:pb-[5.5rem] lg:w-[52%] lg:p-10 lg:pb-[5.5rem] xl:w-[60%] xl:p-12 xl:pb-[5.5rem]">
              <span className="inline-block self-start rounded-full bg-white/12 px-3 py-1 text-xs font-semibold">{b.pill}</span>
              <Headline className="mt-4 line-clamp-4 font-display text-[clamp(1.875rem,2.5vw,2.25rem)] font-extrabold leading-[1.08] tracking-[-0.02em]">
                <span>{b.headline}</span>
                <br />
                <span className="text-brand">{b.accent}</span>
              </Headline>
              <p className="mt-4 line-clamp-3 max-w-md text-[0.9375rem] leading-relaxed text-white/80">{b.copy}</p>
              <div className="mt-auto flex flex-wrap gap-3">
                <ButtonLink href={b.primaryCta.href} size="lg">{b.primaryCta.label} →</ButtonLink>
                {b.secondaryCta && <ButtonLink href={b.secondaryCta.href} variant="outlineLight" size="lg">{b.secondaryCta.label}</ButtonLink>}
              </div>
            </div>
          </div>
        );
      })}

      <TrackerCard />

      {/* Arrows: absolute, fixed spot. No dots. */}
      {count > 1 && <div className="absolute bottom-8 right-6 z-20 flex gap-2 md:right-10" data-hero-arrows>
        <LiquidButton variant="icon" size="none" aria-label="Previous slide" onClick={prev} className="size-9 [--base:rgb(255_255_255/0.12)] [--edge:rgb(255_255_255/0.3)] [--text:#fff]">
          <CaretLeft size="1.125rem" weight="bold" aria-hidden="true" />
        </LiquidButton>
        <LiquidButton variant="icon" size="none" aria-label="Next slide" onClick={next} className="size-9 [--base:rgb(255_255_255/0.12)] [--edge:rgb(255_255_255/0.3)] [--text:#fff]">
          <CaretRight size="1.125rem" weight="bold" aria-hidden="true" />
        </LiquidButton>
      </div>}

      {/* 2px progress line along the bottom edge: it fills over the slide time, restarts on every slide and advances it. */}
      {!reduced && count > 1 && (
        <span aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-0 z-20 h-[0.125rem]">
          <span
            key={shown}
            data-hero-progress
            onAnimationEnd={next}
            className="hero-progress block h-full origin-left bg-brand"
            style={{ animationDuration: `${SLIDE_MS}ms`, animationPlayState: paused ? "paused" : "running" }}
          />
        </span>
      )}
    </section>
  );
}
