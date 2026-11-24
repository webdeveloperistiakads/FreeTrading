import { CaretRight } from "@phosphor-icons/react/ssr";
import { Link } from "@/lib/view-transitions";
import { Logo, LogoMark } from "@/components/brand/Logo";
import { PageKicker, PageLead, PageTitle } from "./parts";
import type { PageMeta } from "@/lib/content/footer-pages";
import "./info.css";

/** Logo lockup: the Logo, a thin divider, then the group name in small muted text. */
export function LogoLockup({ label, className }: { label?: string; className?: string }) {
  return (
    <div className={`i-lockup ${className ?? ""}`}>
      <Logo size="sm" />
      {label && (<><i className="i-lockup-div" aria-hidden="true" /><span>{label}</span></>)}
    </div>
  );
}

/** The large logo mark inside a dashed orange ring that turns slowly. Hidden at 900px and below. */
export function MarkOrbit() {
  return (
    <div className="i-orbit" aria-hidden="true">
      <span className="i-orbit-glow" />
      <span className="i-orbit-ring" />
      <LogoMark size="6rem" className="i-orbit-mark" />
    </div>
  );
}

/** Page frame: container, padding and the breadcrumb "Home › group › page title". */
export function InfoShell({ meta, children }: { meta: Pick<PageMeta, "group" | "groupHref" | "title">; children: React.ReactNode }) {
  return (
    <div className="container-page i-page">
      <nav aria-label="Breadcrumb" className="i-crumbs text-[0.8125rem] text-muted">
        <ol className="flex flex-wrap items-center gap-1.5">
          <li className="flex items-center gap-1.5"><Link href="/" className="hover:text-ink hover:underline">Home</Link><CaretRight size="0.75rem" aria-hidden="true" /></li>
          <li className="flex items-center gap-1.5"><Link href={meta.groupHref} className="hover:text-ink hover:underline">{meta.group}</Link><CaretRight size="0.75rem" aria-hidden="true" /></li>
          <li><span aria-current="page" className="text-ink">{meta.title}</span></li>
        </ol>
      </nav>
      <div className="i-wrap">{children}</div>
    </div>
  );
}

/** Shared by all 14 pages: breadcrumb, then the hero card (logo lockup, kicker, H1, lead, extras, large logo mark), then the page body. */
export function InfoPageLayout({ meta, extra, children }: { meta: PageMeta; extra?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <InfoShell meta={meta}>
      <section className="i-hero2" data-print-hide>
        <div className="min-w-0">
          <LogoLockup label={meta.groupLabel} />
          <div className="mt-5"><PageKicker icon={meta.kickerIcon}>{meta.kicker}</PageKicker></div>
          <PageTitle accent={meta.accent}>{meta.h1}</PageTitle>
          <PageLead>{meta.lead}</PageLead>
          {extra && <div className="mt-6">{extra}</div>}
        </div>
        <MarkOrbit />
      </section>
      {children}
    </InfoShell>
  );
}
