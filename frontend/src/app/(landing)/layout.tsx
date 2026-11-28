import { Link } from "@/lib/view-transitions";
import { Logo } from "@/components/ui/logo";
import { site } from "@/config/site";
import { getSiteInfo } from "@/lib/api/site-info";

/** Minimal chrome for ad landing pages: logo + COD pill, slate footer. No nav, no AI widget. */
export default async function LandingLayout({ children }: { children: React.ReactNode }) {
  const info = await getSiteInfo();
  return (
    <div className="min-h-screen bg-landing">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4">
          <Link href="/" aria-label="Freya Trading home"><Logo /></Link>
          <span className="rounded-full bg-strong px-3 py-1.5 text-xs font-semibold text-white">Cash on delivery</span>
        </div>
      </header>
      <main id="main">{children}</main>
      <footer className="bg-slate py-8 text-center text-sm text-white/80">
        <p>{info.hotline && <>Hotline: {info.hotline} · </>}{site.domain}</p>
        <p className="mt-1">{info.dbid && <>DBID: {info.dbid} · </>}<Link href="/contact" className="underline">Complaint portal (CCMS)</Link></p>
        <p className="mt-1">© 2026 {site.name}</p>
      </footer>
    </div>
  );
}
