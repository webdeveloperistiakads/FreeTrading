"use client";

import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { siFacebook, siInstagram, siMastercard, siVisa, siWhatsapp, siYoutube } from "simple-icons";
import { Link } from "@/lib/view-transitions";
import { placeholders } from "@/config/site";
import { useSiteInfo } from "@/components/site-info";
import { ArrowRight, ArrowUp, ArrowUpRight, CaretDown, Check, Copy, EnvelopeSimple, Phone } from "@/components/ui/icons";
import { LiquidButton } from "@/components/ui/LiquidButton";
import { cn } from "@/lib/utils";
import { SubmitButton, TextInput } from "@/components/forms";
import "./footer-hover.css";

/* ------------------------------------------------------------------ icons */
const SiIcon = ({ path }: { path: string }) => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d={path} />
  </svg>
);
export const ICONS = {
  facebook: <SiIcon path={siFacebook.path} />,
  instagram: <SiIcon path={siInstagram.path} />,
  youtube: <SiIcon path={siYoutube.path} />,
  whatsapp: <SiIcon path={siWhatsapp.path} />,
  call: <Phone weight="regular" aria-hidden="true" />,
  email: <EnvelopeSimple weight="regular" aria-hidden="true" />,
};

export const socials = [
  { key: "facebook", href: placeholders.facebookUrl || "#" },
  { key: "instagram", href: placeholders.instagramUrl || "#" },
  { key: "youtube", href: placeholders.youtubeUrl || "#" },
] as const;

const NAMES = { facebook: "Facebook", instagram: "Instagram", youtube: "YouTube" } as const;

/* ------------------------------------------------------------------ links */
/** A footer link: the underline draws from the left, an arrow slides in, the text never moves sideways. */
export function FooterLink({ href, children, arrow, className }: { href: string; children: React.ReactNode; arrow?: boolean; className?: string }) {
  return (
    <Link href={href} className={cn("f-link", className)}>
      <span className="f-label">{children}</span>
      {arrow && <ArrowUpRight size="0.8125rem" weight="bold" className="f-arrow" aria-hidden="true" />}
    </Link>
  );
}

/* ------------------------------------------------------------------ social buttons */
/** 42px button: the platform colour rises from the bottom on hover, the icon turns white and tilts, a tooltip names the platform. */
export function SocialTile({ kind, href }: { kind: "facebook" | "instagram" | "youtube"; href: string; size?: number | string }) {
  const external = href !== "#";
  return (
    <span className="f-soc">
      <a
        href={href}
        aria-label={NAMES[kind]}
        data-social={kind}
        className="f-social"
        {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
        onClick={(e) => {
          if (!external) e.preventDefault(); // placeholder link: do not jump to the top of the page
        }}
      >
        {ICONS[kind]}
      </a>
      <span className="f-tip" aria-hidden="true">{NAMES[kind]}</span>
    </span>
  );
}

/* ------------------------------------------------------------------ contact rows */
const canHover = () => typeof window !== "undefined" && window.matchMedia("(hover: hover) and (pointer: fine)").matches;

/**
 * Call / WhatsApp / Email. On a desktop (mouse), a click copies the number or address and the chip says "Copied" for 1.6s.
 * On touch devices the row simply opens tel:, wa.me or mailto: (no copy chip).
 */
export function ContactRow({ kind, href, title, value, external }: { kind: "call" | "whatsapp" | "email"; href: string; title: string; value: string; sub?: string; external?: boolean }) {
  const [done, setDone] = useState(false);
  const timer = useRef<number>(0);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const onClick = (e: React.MouseEvent) => {
    if (!canHover()) return; // touch: follow the link
    e.preventDefault();
    void navigator.clipboard?.writeText(value).catch(() => {});
    setDone(true);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setDone(false), 1600);
  };
  return (
    <a href={href} data-contact={kind} className="f-contact" {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})} onClick={onClick}>
      <span className="f-ico" aria-hidden="true">{ICONS[kind]}</span>
      <span className="f-ct">
        <span className="f-ct-t">{title}</span>
        <span className="f-ct-v">{value}</span>
      </span>
      <span className="f-copy" data-done={done || undefined} role="status" aria-live="polite">
        {done ? <Check size="0.8125rem" weight="bold" aria-hidden="true" /> : <Copy size="0.8125rem" aria-hidden="true" />}
        {done ? "Copied" : "Copy"}
      </span>
    </a>
  );
}

/* ------------------------------------------------------------------ newsletter (mock only) */
export function Newsletter() {
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "loading" | "done" | "error">("idle");
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email)) {
      setState("error");
      return;
    }
    setState("loading");
    window.setTimeout(() => setState("done"), 700);
  };
  return (
    <div className="flex w-full flex-col gap-4 md:flex-row md:items-center md:justify-between md:gap-6">
      <div className="flex items-center gap-3.5">
        <span className="grid size-11 shrink-0 place-items-center rounded-2xl border border-brand/30 bg-brand/15 text-brand shadow-[0_0_1.5rem_-0.25rem_rgb(248_107_27/0.5)]" aria-hidden="true">
          <EnvelopeSimple size="1.375rem" />
        </span>
        <div>
          <h2 className="font-display text-[1.125rem] font-bold leading-tight text-white">Stay in the loop</h2>
          <p className="mt-0.5 text-[0.8125rem] leading-snug text-white/70">Flash deals, new verified stores and offers. No spam.</p>
        </div>
      </div>
      {state === "done" ? (
        <p role="status" data-newsletter-done className="flex items-center gap-3 text-[0.9375rem] font-bold text-white">
          <span className="flex size-8 items-center justify-center rounded-full bg-brand">
            <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <motion.path d="M5 12.5l4.5 4.5L19 7.5" strokeDasharray={20} initial={{ strokeDashoffset: 20 }} animate={{ strokeDashoffset: 0 }} transition={{ duration: 0.45, ease: "easeOut" }} />
            </svg>
          </span>
          You&apos;re in! Check your inbox.
        </p>
      ) : (
        <form onSubmit={submit} noValidate className="ff-dark w-full md:w-auto">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-start">
            <div className="min-w-0 flex-1 sm:w-[17rem] sm:flex-none">
              <TextInput
                type="email"
                icon={EnvelopeSimple}
                value={email}
                onChange={(e) => { setEmail(e.target.value); if (state === "error") setState("idle"); }}
                placeholder="Your email address"
                aria-label="Email address"
                autoComplete="email"
                error={state === "error" ? "Enter a valid email address." : undefined}
              />
            </div>
            <SubmitButton status={state === "loading" ? "loading" : "idle"} labels={{ idle: "Subscribe", loading: "Subscribing…" }} icon={<ArrowRight size="1rem" weight="bold" />} className="f-subscribe w-full sm:w-auto" />
          </div>
        </form>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ link columns (accordion on mobile) */
export function LinkColumn({ title, links }: { title: string; links: readonly (readonly [string, string])[] }) {
  const [open, setOpen] = useState(false);
  return (
    <nav aria-label={title} className="border-b border-white/10 md:border-0">
      <LiquidButton
        type="button"
        variant="soft"
        bare
        size="none"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="h-10 w-full justify-between rounded-none px-0 font-sans text-[0.75rem] font-bold uppercase tracking-wider [--on-water:#fff] [--text:#fff] [--water:rgb(255_255_255/0.06)] md:pointer-events-none md:mb-2.5 md:h-auto md:justify-start md:py-0"
      >
        {title}
        <CaretDown size="1rem" aria-hidden="true" className={cn("transition-transform duration-300 md:hidden", open && "rotate-180")} />
      </LiquidButton>
      <ul className={cn("f-links space-y-0.5 pb-4 text-[0.8438rem] md:block md:pb-0", open ? "block" : "hidden")}>
        {links.map(([label, href]) => (
          <li key={label}>
            <FooterLink href={href} arrow>{label}</FooterLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/* ------------------------------------------------------------------ partner and payment marks */
const mark = "f-chip inline-flex h-6 items-center rounded-md border border-white/10 bg-white/[0.04] px-2.5 text-white/60";
export function Partner({ name, children }: { name: string; color?: string; children: React.ReactNode }) {
  return (
    <span aria-label={name} role="img" className={mark}>
      {children}
    </span>
  );
}
const Word = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <span aria-hidden="true" className={cn("font-display text-[0.75rem] font-extrabold leading-none tracking-tight", className)}>{children}</span>
);
export const PartnerMarks = () => (
  <div className="flex flex-wrap gap-1.5">
    <Partner name="Pathao" color="#E8212B"><Word>Pathao</Word></Partner>
    <Partner name="Steadfast" color="#2D6CDF"><Word>Steadfast</Word></Partner>
    <Partner name="RedX" color="#E1251B"><Word>Red<span className="font-black">X</span></Word></Partner>
  </div>
);
export const PaymentMarks = () => {
  const online = useSiteInfo().online_payment_methods;
  const later = [!online.includes("bkash") && "bKash", !online.includes("nagad") && "Nagad", "Visa", "Mastercard"].filter(Boolean).join(", ");
  return (
  <div className="flex flex-wrap items-center gap-1.5">
    <span className="inline-flex h-6 items-center rounded-full bg-brand px-2.5 text-[0.6875rem] font-semibold text-white">Cash on delivery</span>
    {online.includes("bkash") && <span aria-label="bKash" className={mark}><Word className="text-[0.6875rem]">bKash</Word></span>}
    {online.includes("nagad") && <span aria-label="Nagad" className={mark}><Word className="text-[0.6875rem]">Nagad</Word></span>}
    <span className="flex items-center gap-1.5 opacity-70" aria-label={`Coming later: ${later}`}>
      {!online.includes("bkash") && <span aria-hidden="true" className={mark}><Word className="text-[0.6875rem]">bKash</Word></span>}
      {!online.includes("nagad") && <span aria-hidden="true" className={mark}><Word className="text-[0.6875rem]">Nagad</Word></span>}
      <span aria-hidden="true" className={mark}><svg viewBox="0 0 24 24" className="h-4 w-6" fill="currentColor"><path d={siVisa.path} /></svg></span>
      <span aria-hidden="true" className={mark}><svg viewBox="0 0 24 24" className="h-4 w-6" fill="currentColor"><path d={siMastercard.path} /></svg></span>
      <span className="inline-flex h-6 items-center whitespace-nowrap rounded-full border border-dashed border-white/30 px-2.5 text-[0.6875rem] font-semibold text-white/60">Coming later</span>
    </span>
  </div>
  );
};

/* ------------------------------------------------------------------ back to top */
export function BackToTop() {
  return (
    <button
      type="button"
      className="f-top"
      aria-label="Back to top"
      data-back-to-top
      onClick={() => window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })}
    >
      <ArrowUp size="1rem" weight="bold" aria-hidden="true" />
    </button>
  );
}

export { Check };
