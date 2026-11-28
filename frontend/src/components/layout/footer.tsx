"use client";

import { motion, useReducedMotion } from "framer-motion";
import { Logo } from "@/components/ui/logo";
import { t } from "@/lib/messages";
import { site } from "@/config/site";
import { useSiteInfo } from "@/components/site-info";
import { telHref, whatsappHref } from "@/lib/company";
import { BackToTop, ContactRow, FooterLink, LinkColumn, Newsletter, PartnerMarks, PaymentMarks, SocialTile, socials } from "@/components/layout/footer-parts";

const columns = [
  {
    title: t.footer.care,
    links: [
      ["Help centre", "/help"],
      ["How to buy", "/how-to-buy"],
      ["Track your order", "/track-order"],
      ["Returns & refunds", "/returns"],
      ["Contact us", "/contact"],
    ],
  },
  {
    title: t.footer.company,
    links: [
      ["About us", "/about"],
      ["Terms & conditions", "/terms"],
      ["Privacy policy", "/privacy"],
      ["Refund policy", "/refund-policy"],
      ["Shipping policy", "/shipping-policy"],
    ],
  },
  {
    title: t.footer.sell,
    links: [
      ["Sell on Freya Trading", "/sell"],
      ["Seller Center login", "/seller/login"],
      ["Subscription plans", "/seller/plans"],
      ["Seller policy", "/seller/policy"],
    ],
  },
] as const;

const NOISE =
  "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='160' height='160' filter='url(%23n)'/%3E%3C/svg%3E\")";

const legal = [
  ["Terms", "/terms"],
  ["Privacy", "/privacy"],
  ["Refund policy", "/refund-policy"],
  ["Cookies", "/privacy#cookies"],
] as const;

const label = "shrink-0 text-[0.6875rem] font-semibold uppercase tracking-wider text-white/50 lg:mb-1.5";
const group3 = "flex flex-wrap items-center gap-x-3 gap-y-1.5 lg:block";

/**
 * Compact premium footer (about 400px tall on desktop). One row holds the brand, the three link columns and the contact
 * rows; the trust row is a single line; the giant outlined wordmark is absolutely positioned behind the bottom bar, so it
 * adds no height.
 */
export function Footer() {
  const info = useSiteInfo();
  const reachable = Boolean(info.hotline || info.whatsapp || info.support_email);
  const reduce = useReducedMotion();
  // The footer reveals once with a soft stagger: columns fade up 16px, 60ms apart.
  const group = { hidden: {}, show: { transition: { staggerChildren: 0.06 } } };
  const item = { hidden: { opacity: 0, y: reduce ? 0 : 16 }, show: { opacity: 1, y: 0, transition: { duration: reduce ? 0.15 : 0.5, ease: [0.22, 1, 0.36, 1] as const } } };
  const view = { once: true, margin: "-40px" } as const;

  return (
    <footer data-footer className="relative mt-16 text-white/70">
      {/* background layers are clipped here, so the CTA band can overlap the top edge */}
      <div aria-hidden="true" className="absolute inset-0 overflow-hidden bg-[#121418]">
        <div className="absolute inset-0 bg-[radial-gradient(60%_50%_at_0%_0%,rgb(248_107_27/0.10),transparent_70%),radial-gradient(55%_45%_at_100%_100%,rgb(248_107_27/0.06),transparent_70%)]" />
        <div className="absolute inset-0 opacity-[0.03]" style={{ backgroundImage: NOISE }} />
        <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-brand to-transparent" />
        {/* watermark: behind the bottom bar, only the top ~60% of the letters shows */}
        <motion.div
          data-watermark
          initial={reduce ? { opacity: 0 } : { opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: reduce ? 0.2 : 1.4, ease: [0.22, 1, 0.36, 1] }}
          className="absolute inset-x-0 select-none whitespace-nowrap text-center font-display font-extrabold uppercase leading-[0.8] tracking-tight text-transparent"
          style={{ fontSize: "clamp(48px, 8vw, 120px)", bottom: "calc(clamp(48px, 8vw, 120px) * -0.3)", WebkitTextStroke: "1px rgb(255 255 255 / 0.05)" }}
        >
          Freya Trading
        </motion.div>
      </div>

      <div className="container-page relative pt-[5.25rem] md:pt-[6.5rem] lg:pt-14">
        {/* 1. glass newsletter band, overlapping the top edge by 38px */}
        <motion.div
          initial={{ opacity: 0, y: reduce ? 0 : 16 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={view}
          transition={{ duration: reduce ? 0.15 : 0.5, ease: [0.22, 1, 0.36, 1] }}
          className="absolute inset-x-4 top-0 mx-auto max-w-[56rem] -translate-y-1/2 overflow-hidden rounded-[1.375rem] border border-white/10 px-4 py-4 shadow-[0_24px_48px_-24px_rgb(0_0_0/0.8)] backdrop-blur-xl md:px-6 lg:flex lg:items-center"
          data-newsletter
          style={{ background: "radial-gradient(22rem 9rem at 0% 0%, rgb(248 107 27 / 0.22), transparent 70%), linear-gradient(rgb(255 255 255 / 0.04), rgb(255 255 255 / 0.04)), rgb(22 25 30 / 0.94)" }}
        >
          <Newsletter />
        </motion.div>

        {/* 2. one row: brand, three link columns, contact */}
        <motion.div variants={group} initial="hidden" whileInView="show" viewport={view} className="grid gap-x-8 gap-y-2 md:gap-y-4 md:grid-cols-6 lg:grid-cols-[1.3fr_1fr_1fr_1fr_1.2fr] lg:gap-y-0">
          <motion.div variants={item} className="order-1 space-y-3 md:col-span-3 lg:col-span-1">
            <Logo variant="dark" className="[&_img]:size-7 [&>span:last-child]:text-[1.125rem]" />
            <p className="line-clamp-3 max-w-none text-[0.8125rem] leading-[1.55] sm:max-w-[16.25rem]">{t.footer.tagline}</p>
            <div className="flex items-center gap-3 sm:block">
              <div className="text-[0.6875rem] font-semibold uppercase tracking-wider text-white/50 sm:mb-2">Follow us</div>
              <div className="flex gap-2">
                {socials.map((s) => (
                  <SocialTile key={s.key} kind={s.key} href={s.href} size="2.25rem" />
                ))}
              </div>
            </div>
          </motion.div>

          <motion.div variants={item} className="order-2 md:col-span-3 lg:order-5 lg:col-span-1">
            {reachable && <h2 className="mb-3 font-sans text-[0.75rem] font-bold uppercase tracking-wider text-white">Contact us</h2>}
            <div className="space-y-2 lg:space-y-3">
              {info.hotline && <ContactRow kind="call" href={telHref(info.hotline)} title="Call us" value={info.hotline} sub="Sat–Thu, 9 AM – 10 PM" />}
              {info.whatsapp && <ContactRow kind="whatsapp" external href={whatsappHref(info.whatsapp)} title="WhatsApp" value={info.whatsapp} sub="Chat with support" />}
              {info.support_email && <ContactRow kind="email" href={`mailto:${info.support_email}`} title="Email" value={info.support_email} sub="We reply within 24 hours" />}
            </div>
          </motion.div>

          {columns.map((col) => (
            <motion.div key={col.title} variants={item} className="order-3 md:col-span-2 lg:order-2 lg:col-span-1">
              <LinkColumn title={col.title} links={col.links} />
            </motion.div>
          ))}
        </motion.div>

        {/* 3. trust row: one line, three groups */}
        <motion.div variants={group} initial="hidden" whileInView="show" viewport={view} className="mt-4 flex flex-col gap-2.5 border-t border-white/[0.08] pt-4 sm:mt-6 sm:gap-3 sm:pt-5 lg:flex-row lg:items-start lg:justify-between">
          <motion.div variants={item} className={group3}>
            <div className={label}>{t.footer.partners}</div>
            <PartnerMarks />
          </motion.div>
          <motion.div variants={item} className={group3}>
            <div className={label}>{t.footer.payment}</div>
            <PaymentMarks />
          </motion.div>
          <motion.div variants={item} className={group3}>
            <div className={label}>{t.footer.registered}</div>
            <div className="flex flex-wrap items-center gap-2">
              {info.dbid && <span className="inline-flex h-6 items-center rounded-full border border-white/20 px-2.5 text-[0.6875rem] font-semibold text-white/90">DBID: {info.dbid}</span>}
              <FooterLink href="/contact" className="text-[0.75rem] font-semibold">{t.footer.ccms}</FooterLink>
            </div>
          </motion.div>
        </motion.div>

        {/* 4. bottom bar, 48px, above the watermark */}
        <div className="relative mt-3 flex flex-col-reverse items-center justify-between gap-2 border-t border-white/[0.08] py-2.5 text-[0.7812rem] sm:h-12 sm:flex-row sm:py-0">
          <span>© 2026 {site.name} · {site.domain}</span>
          <div className="flex flex-wrap items-center justify-center gap-x-5 gap-y-2">
            <nav aria-label="Legal" className="f-links flex flex-wrap justify-center gap-x-5 gap-y-1">
              {legal.map(([text, href]) => (
                <FooterLink key={text} href={href} className="text-[0.8125rem]">{text}</FooterLink>
              ))}
            </nav>
            <BackToTop />
          </div>
        </div>
        <div aria-hidden="true" className="h-0 sm:h-6" />
      </div>
    </footer>
  );
}

/** One-line footer for the product page: same legal links, plus the three social icons. */
export function FooterCompact() {
  const info = useSiteInfo();
  return (
    <footer className="mt-12 bg-[#121418] py-4 text-xs text-white/70">
      <div className="container-page flex flex-wrap items-center justify-between gap-4">
        <span>© 2026 {site.name}{info.dbid && ` · DBID: ${info.dbid}`}</span>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <div className="flex gap-2 pt-5" aria-label="Follow us">
            {socials.map((s) => (
              <SocialTile key={s.key} kind={s.key} href={s.href} size="2.25rem" />
            ))}
          </div>
          <nav aria-label="Legal" className="flex flex-wrap gap-4">
            <FooterLink href="/terms">Terms</FooterLink>
            <FooterLink href="/privacy">Privacy</FooterLink>
            <FooterLink href="/refund-policy">Refund policy</FooterLink>
            <FooterLink href="/contact">{t.footer.ccms}</FooterLink>
          </nav>
        </div>
      </div>
    </footer>
  );
}
