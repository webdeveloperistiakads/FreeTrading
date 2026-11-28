"use client";

/** Texts we sent or tried to send. Phone numbers arrive masked; message words are never stored. */
import { useCallback, useEffect, useState } from "react";
import { listSms, smsSummary, type SmsStatus, type SmsSummary } from "@/lib/api/admin";
import { PageHead } from "@/components/seller/parts";
import { Chip, Filter, Table, usePages, when } from "./kit";

const FILTERS: Record<string, SmsStatus | undefined> = { All: undefined, Queued: "queued", Sent: "sent", Failed: "failed" };

export function SmsLog() {
  const [filter, setFilter] = useState("All");
  const load = useCallback((cursor?: string) => listSms(FILTERS[filter], cursor), [filter]);
  const { items, placeholder, moreButton } = usePages(load);
  const [summary, setSummary] = useState<SmsSummary | null>(null);
  useEffect(() => { void smsSummary().then(setSummary).catch(() => setSummary(null)); }, []);
  return (
    <>
      <PageHead title="SMS log" text="Texts sent or tried, newest first. Message words are never stored." />
      {summary && (
        <p role="status" className={`rounded-card border p-4 text-sm ${summary.alert ? "border-danger bg-surface font-semibold text-danger" : "border-line bg-surface"}`}>
          Last {summary.window_minutes} minutes: <b>{summary.failed} failed</b> of {summary.total} ({summary.failed_percent}%).
          {summary.alert && " More than 5% failed: check the SMS company and your credit."}
        </p>
      )}
      <Filter label="Status" choices={FILTERS} value={filter} onChange={setFilter} />
      {placeholder ?? (
        <Table rows={items} rowKey={(r) => r.id} empty="No texts yet." columns={[
          { head: "When", cell: (r) => <span className="whitespace-nowrap">{when(r.created_at)}</span> },
          { head: "To", cell: (r) => <span className="whitespace-nowrap">{r.to_phone}</span> },
          { head: "Kind", cell: (r) => <>{r.template.replace(/_/g, " ")}<span className="block text-xs text-muted">{r.parts} part{r.parts === 1 ? "" : "s"}</span></> },
          { head: "Sent by", cell: (r) => <>{r.provider}<span className="block max-w-[12rem] truncate text-xs text-muted">{r.provider_message_id ?? ""}</span></> },
          { head: "Status", cell: (r) => <><Chip status={r.status} /><span className="block text-xs text-muted">{r.attempts} {r.attempts === 1 ? "try" : "tries"}</span></> },
          { head: "Problem", cell: (r) => <span className="block max-w-[20rem] break-words text-xs">{r.error ?? "–"}</span> },
        ]} />
      )}
      {moreButton}
    </>
  );
}
