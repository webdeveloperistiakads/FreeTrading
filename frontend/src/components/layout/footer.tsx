import { Link } from "next-view-transitions";
import { Logo } from "@/components/ui/logo";
import { t } from "@/lib/messages";
import { placeholders, site } from "@/config/site";

const columns = [
  {
    title: t.footer.care,
    links: [
      ["Help centre", "/help"],
      ["How to buy", "/how-to-buy"],
      ["Track your order", "/track"],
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
      ["Sell on Freya Trading", "/coming-soon"],
      ["Seller Center login", "/coming-soon"],
      ["Subscription plans", "/coming-soon"],
      ["Seller policy", "/seller-policy"],
    ],
  },
] as const;

const chip = "rounded-full border border-white/20 px-3 py-1 text-xs font-semibold";

export function Footer() {
  return (
    <footer className="mt-16 bg-slate-deep text-white/80">
      <div className="container-page grid gap-10 py-12 md:grid-cols-[1.4fr_repeat(3,1fr)]">
        <div className="space-y-4">
          <Logo variant="dark" />
          <p className="max-w-xs text-sm leading-relaxed">{t.footer.tagline}</p>
          <p className="text-sm">Hotline <span className="font-semibold text-white">{placeholders.hotline}</span></p>
          <p className="text-sm">Email <span className="font-semibold text-white">{placeholders.supportEmail}</span></p>
        </div>
        {columns.map((col) => (
          <nav key={col.title} aria-label={col.title}>
            <h2 className="mb-3 font-sans text-[13px] font-bold uppercase tracking-wider text-white">{col.title}</h2>
            <ul className="space-y-2 text-sm">
              {col.links.map(([label, href]) => (
                <li key={label}><Link href={href} className="link-slide link-slide hover:text-white">{label}</Link></li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="border-t border-white/10">
        <div className="container-page grid gap-6 py-6 md:grid-cols-3">
          <div>
            <div className="eyebrow mb-2 text-white/50">{t.footer.partners}</div>
            <div className="flex flex-wrap gap-2">{site.couriers.map((c) => <span key={c} className={chip}>{c}</span>)}</div>
          </div>
          <div>
            <div className="eyebrow mb-2 text-white/50">{t.footer.payment}</div>
            <div className="flex flex-wrap gap-2">
              <span className="rounded-full bg-brand px-3 py-1 text-xs font-semibold text-white">Cash on delivery</span>
              <span className="rounded-full border border-dashed border-white/30 px-3 py-1 text-xs font-semibold">{t.footer.later}</span>
            </div>
          </div>
          <div>
            <div className="eyebrow mb-2 text-white/50">{t.footer.registered}</div>
            <div className="flex flex-wrap items-center gap-2">
              <span className={chip}>DBID: {placeholders.dbid}</span>
              <Link href="/contact" className="text-xs font-semibold underline">{t.footer.ccms}</Link>
            </div>
          </div>
        </div>
      </div>
      <div className="border-t border-white/10 py-4 text-center text-xs text-white/60">© 2026 {site.name} · {site.domain}</div>
    </footer>
  );
}

export function FooterCompact() {
  return (
    <footer className="mt-12 bg-slate-deep py-4 text-xs text-white/70">
      <div className="container-page flex flex-wrap items-center justify-between gap-3">
        <span>© 2026 {site.name} · DBID: {placeholders.dbid}</span>
        <nav aria-label="Legal" className="flex flex-wrap gap-4">
          <Link href="/terms" className="link-slide hover:text-white">Terms</Link>
          <Link href="/privacy" className="link-slide hover:text-white">Privacy</Link>
          <Link href="/refund-policy" className="link-slide hover:text-white">Refund policy</Link>
          <Link href="/contact" className="link-slide hover:text-white">{t.footer.ccms}</Link>
        </nav>
      </div>
    </footer>
  );
}
