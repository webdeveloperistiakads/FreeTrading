import { Link } from "@/lib/view-transitions";
import { ButtonLink } from "@/components/ui/button";
import { Faq } from "./client";
import { ChatButton } from "./ChatButton";
import { InfoTile, SectionHead } from "./parts";
import type { Card, Cta, Faq as FaqItem, Step } from "@/lib/content/footer-pages";

/** Numbered cards (01, 02 …) under a heading. */
export function CardsSection({ heading, items, cols = 3 }: { heading: string; items: Card[]; cols?: 2 | 3 | 4 }) {
  return (
    <section className="grid gap-4">
      <SectionHead title={heading} />
      <div className={`i-grid i-g${cols}`}>
        {items.map((c, i) => <InfoTile key={c.title} n={i + 1} title={c.title} text={c.text} href={c.href} meta={c.meta} />)}
      </div>
    </section>
  );
}

/** Numbered tiles on a dashed line; a vertical list on mobile. */
export function StepsSection({ heading, steps }: { heading: string; steps: Step[] }) {
  return (
    <section className="grid gap-6">
      <SectionHead title={heading} />
      <ol className="i-steps" style={{ "--n": steps.length } as React.CSSProperties}>
        {steps.map((s, i) => (
          <li key={s.title} className="i-step">
            <span className="i-step-n">{String(i + 1).padStart(2, "0")}</span>
            <h3>{s.title}</h3>
            <p>{s.text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

/** Title and "Can't find your answer? Contact us" on the left, questions on the right (first one open). */
export function FaqSection({ heading, items }: { heading: string; items: FaqItem[] }) {
  return (
    <section className="grid gap-6 md:grid-cols-[20rem_1fr]">
      <div className="i-faq-side">
        <h2 className="i-h2">{heading}</h2>
        <p className="i-sub">Can&apos;t find your answer? <Link href="/contact">Contact us</Link></p>
      </div>
      <Faq items={items} firstOpen />
    </section>
  );
}

/** Orange gradient band: title, text and buttons. */
export function CtaBand({ cta }: { cta: Cta }) {
  return (
    <section className="i-bar">
      <div>
        <h2>{cta.title}</h2>
        <p className="mt-1 text-[0.875rem] text-muted">{cta.text}</p>
      </div>
      <div className="flex flex-wrap gap-2.5">
        {cta.buttons.map((b) =>
          b.chat ? (
            <ChatButton key={b.label} className="inline-flex h-12 items-center gap-2 rounded-control bg-brand px-6 text-[0.9375rem] font-bold text-white hover:bg-brand-hover">{b.label}</ChatButton>
          ) : (
            <ButtonLink key={b.label} href={b.href ?? "/contact"} size="lg" variant={b.primary ? undefined : "outline"}>{b.label}</ButtonLink>
          ),
        )}
      </div>
    </section>
  );
}

/** A heading with plain paragraphs in a card. */
export function TextBlock({ heading, paragraphs }: { heading: string; paragraphs: string[] }) {
  return (
    <section className="i-card grid gap-3">
      <h2 className="i-h2">{heading}</h2>
      {paragraphs.map((p) => <p key={p} className="max-w-[46rem] text-[0.9375rem] leading-relaxed text-muted">{p}</p>)}
    </section>
  );
}

/** A row of action buttons for the hero (first one primary unless told otherwise). */
export function HeroButtons({ buttons }: { buttons: { label: string; href?: string; primary?: boolean }[] }) {
  return (
    <div className="i-actions">
      {buttons.map((b) => <ButtonLink key={b.label} href={b.href ?? "/"} size="lg" variant={b.primary ? undefined : "outline"}>{b.label}</ButtonLink>)}
    </div>
  );
}
