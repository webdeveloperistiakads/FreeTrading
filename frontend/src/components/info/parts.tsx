import { Link } from "@/lib/view-transitions";
import { Breadcrumb } from "@/components/ui/overlays";
import { Ico } from "./icon";
import "./info.css";

export function PageKicker({ icon, children }: { icon?: string; children: React.ReactNode }) {
  return (
    <span className="i-kicker">
      {icon && <Ico name={icon} size="1rem" />}
      {children}
    </span>
  );
}

/** Title with the part in <em> shown in orange: pass `accent` to highlight one phrase of `children`. */
export function PageTitle({ children, accent, as: As = "h1", className }: { children: string; accent?: string; as?: "h1" | "h2"; className?: string }) {
  const i = accent ? children.indexOf(accent) : -1;
  return (
    <As className={`i-title ${className ?? ""}`}>
      {i < 0 ? children : (<>{children.slice(0, i)}<em>{accent}</em>{children.slice(i + (accent as string).length)}</>)}
    </As>
  );
}

export function PageLead({ children }: { children: React.ReactNode }) {
  return <p className="i-lead">{children}</p>;
}

export type Tone = "orange" | "green" | "blue" | "neutral" | "red";

export function InfoTile({ icon, n, tone = "orange", title, text, href, meta }: { icon?: string; n?: number; tone?: Tone; title: string; text?: string; href?: string; meta?: string }) {
  const inner = (
    <>
      <span className={`i-ico ${tone === "orange" ? "" : tone}`}>{n !== undefined ? <b className="i-num">{String(n).padStart(2, "0")}</b> : <Ico name={icon ?? "Question"} size="1.3125rem" />}</span>
      <h3>{title}</h3>
      {text && <p>{text}</p>}
      {meta && <p className="!text-[0.7812rem] font-semibold !text-brand">{meta}</p>}
    </>
  );
  return href ? <Link href={href} className="i-tile">{inner}</Link> : <div className="i-tile hov">{inner}</div>;
}

/** The page frame: padding, breadcrumb "Home › Group › Page", and the shared styles. */
export function InfoPage({ group, groupHref, page, children, narrow }: { group?: string; groupHref?: string; page: string; children: React.ReactNode; narrow?: boolean }) {
  const items = [{ label: "Home", href: "/" }, ...(group ? [{ label: group, href: groupHref }] : []), { label: page }];
  return (
    <div className={`container-page i-page ${narrow ? "max-w-4xl" : ""}`}>
      <div className="i-crumbs"><Breadcrumb items={items} /></div>
      <div className="i-wrap">{children}</div>
    </div>
  );
}

export function SectionHead({ title, sub }: { title: string; sub?: string }) {
  return (
    <div>
      <h2 className="i-h2">{title}</h2>
      {sub && <p className="i-sub">{sub}</p>}
    </div>
  );
}
