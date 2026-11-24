import { Info, Clock, CalendarBlank } from "@phosphor-icons/react/ssr";
import { InfoPageLayout, LogoLockup } from "./InfoPageLayout";
import { InfoTile } from "./parts";
import { Ico } from "./icon";
import { Toc } from "./Toc";
import { PrintChip } from "./client";
import { legalChips, legalClosing, type Block, type LegalDoc } from "@/lib/content/footer-pages";

function Blocks({ blocks }: { blocks: Block[] }) {
  return (
    <>
      {blocks.map((b, i) => {
        if ("p" in b) return <p key={i}>{b.p}</p>;
        if ("list" in b) return <ul key={i}>{b.list.map((l) => <li key={l}>{l}</li>)}</ul>;
        if ("note" in b) return <div key={i} className="i-note"><Info size="1.25rem" aria-hidden="true" /><p style={{ color: "var(--ink)" }}><b>{b.note.title}</b> {b.note.text}</p></div>;
        if ("table" in b)
          return (
            <div key={i} className="i-tablewrap">
              <table className="i-table">
                <thead><tr>{b.table.head.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
                <tbody>{b.table.rows.map((r) => <tr key={r[0]}><td>{r[0]}</td><td>{r[1]}</td></tr>)}</tbody>
              </table>
            </div>
          );
        if ("zones" in b)
          return (
            <div key={i} className="i-grid i-g2">
              {b.zones.map((z) => (
                <div key={z.name} className="i-card !p-5">
                  <div className="text-[0.8125rem] font-bold text-muted">{z.name}</div>
                  <div className="mt-1 text-[1.875rem] font-extrabold">{z.fee}</div>
                  <div className="mt-1 text-[0.875rem] font-semibold">{z.time}</div>
                  <div className="text-[0.8438rem] text-muted">{z.note}</div>
                </div>
              ))}
            </div>
          );
        if ("tiles" in b)
          return (
            <div key={i} className="grid gap-3">
              <div className="i-grid i-g3">
                {b.tiles.map((t) => (
                  <div key={t.label} className="i-card flex items-center gap-3 !p-3.5">
                    <span className="i-ico red"><Ico name={t.icon} size="1.25rem" /></span>
                    <span className="text-[0.875rem] font-semibold">{t.label}</span>
                  </div>
                ))}
              </div>
              <p className="!text-[0.8125rem]">{b.footnote}</p>
            </div>
          );
        return (
          <div key={i} className="i-grid i-g3">
            {b.strikes.map((s) => (
              <div key={s.title} className="i-card !p-5" style={{ borderTop: `3px solid ${s.tone === "amber" ? "var(--warn)" : s.tone === "orange" ? "var(--brand)" : "var(--danger-c)"}` }}>
                <div className="text-[0.9375rem] font-bold">{s.title}</div>
                <p className="!mt-1 !text-[0.8438rem]">{s.text}</p>
              </div>
            ))}
          </div>
        );
      })}
    </>
  );
}

/** Legal pages: hero with chips, optional summary cards, sticky "On this page" table of contents, and the article with its letterhead. */
export function LegalLayout({ doc }: { doc: LegalDoc }) {
  const toc = doc.sections.map((s) => ({ id: s.id, title: s.title }));
  const { meta } = doc;
  return (
    <InfoPageLayout
      meta={meta}
      extra={
        <div className="flex flex-wrap gap-2">
          <span className="i-chip brand"><CalendarBlank size="0.9375rem" aria-hidden="true" />{legalChips.updated}</span>
          <span className="i-chip"><Clock size="0.9375rem" aria-hidden="true" />{doc.readMinutes} min read</span>
          <span className="i-chip">{legalChips.version}</span>
          <PrintChip label={`${legalChips.pdf}: ${meta.title}`} />
        </div>
      }
    >
      {doc.summary && (
        <div className="i-grid i-g3 i-summary">
          {doc.summary.map((c, i) => <InfoTile key={c.title} n={i + 1} title={c.title} text={c.text} />)}
        </div>
      )}
      <div className="i-legal-body">
        <Toc items={toc} label={legalChips.toc} />
        <article className="i-article">
          <div className="i-letterhead">
            <LogoLockup />
            <div className="i-letterhead-meta"><b>{meta.title}</b>{legalChips.effective}</div>
          </div>
          {doc.sections.map((s, i) => (
            <section key={s.id} id={s.id} className="i-sec" data-sec>
              <h2><span>{String(i + 1).padStart(2, "0")}</span>{s.title}</h2>
              <Blocks blocks={s.blocks} />
            </section>
          ))}
          <p className="i-closing">{legalClosing}</p>
        </article>
      </div>
    </InfoPageLayout>
  );
}
