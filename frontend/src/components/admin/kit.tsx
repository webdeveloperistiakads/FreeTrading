"use client";

/** Small pieces every admin screen uses: tables, paged lists, filters and the one form dialog. */
import { useCallback, useEffect, useRef, useState } from "react";
import { MagnifyingGlass } from "@phosphor-icons/react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { EmptyState, SegmentedControl, Skeleton, StatusChip } from "@/components/ui/primitives";
import { Checkbox, Select, TextArea, TextInput } from "@/components/forms";
import { useAction } from "@/components/seller/parts";

export const tk = (poisha: number | null | undefined) =>
  poisha === null || poisha === undefined ? "–" : `${poisha < 0 ? "-" : ""}Tk ${(Math.abs(poisha) / 100).toLocaleString("en-US", { maximumFractionDigits: 2 })}`;

export const when = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Dhaka" }) : "–";

/** "1,250.5" or "-20" -> poisha, or null when it is not an amount. */
export function amount(text: string): number | null {
  const clean = text.replace(/,/g, "").trim();
  if (!/^-?\d+(\.\d{1,2})?$/.test(clean)) return null;
  return Math.round(Number(clean) * 100);
}

type Tone = "neutral" | "warning" | "success" | "danger" | "brand";
const TONES: Record<string, Tone> = {
  sent: "success", queued: "warning", review: "danger", expired: "neutral", open_problem: "warning",
  active: "success", approved: "success", paid: "success", processed: "success", delivered: "success", collected: "success",
  pending: "warning", pending_kyc: "warning", in_review: "warning", pending_review: "warning", processing: "brand", unpaid: "warning",
  open: "warning", waiting_customer: "brand", resolved: "success", requested: "warning", pickup_booked: "brand", received: "brand", refunded: "success",
  rejected: "danger", suspended: "danger", failed: "danger", blocked: "danger", delivery_failed: "danger", returned_to_seller: "danger",
};
export const Chip = ({ status }: { status: string }) => <StatusChip tone={TONES[status] ?? "neutral"}>{status.replace(/_/g, " ")}</StatusChip>;

export interface Column<T> {
  head: string;
  cell: (row: T) => React.ReactNode;
  className?: string;
}

export function Table<T>({ columns, rows, rowKey, empty = "Nothing here yet." }: { columns: Column<T>[]; rows: T[]; rowKey: (row: T) => string; empty?: string }) {
  if (rows.length === 0) return <EmptyState title={empty} />;
  return (
    <div className="overflow-x-auto rounded-card border border-line bg-surface">
      <table className="w-full min-w-[40rem] text-left text-sm">
        <thead>
          <tr className="border-b border-line text-[0.7rem] uppercase tracking-wide text-muted">
            {columns.map((c) => <th key={c.head} scope="col" className={`px-4 py-3 font-semibold ${c.className ?? ""}`}>{c.head}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row) => (
            <tr key={rowKey(row)} data-row={rowKey(row)} className="align-middle">
              {columns.map((c) => <td key={c.head} className={`px-4 py-3 ${c.className ?? ""}`}>{c.cell(row)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** A cursor list: first page on change of `load`, then "Load more". */
export function usePages<T>(load: (cursor?: string) => Promise<{ items: T[]; next_cursor?: string | null }>) {
  const [items, setItems] = useState<T[] | null>(null);
  const [next, setNext] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const latest = useRef(0); // an older answer must not replace a newer one
  const reload = useCallback(async () => {
    const mine = ++latest.current;
    try {
      const page = await load();
      if (mine !== latest.current) return;
      setItems(page.items);
      setNext(page.next_cursor ?? null);
      setError(null);
    } catch (e) {
      if (mine === latest.current) setError((e as Error).message);
    }
  }, [load]);
  useEffect(() => { setItems(null); void reload(); }, [reload]);
  const more = async () => {
    setBusy(true);
    try {
      const page = await load(next!);
      setItems((list) => [...(list ?? []), ...page.items]);
      setNext(page.next_cursor ?? null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const placeholder = error ? <EmptyState title="Could not load this" body={error} action={<Button onClick={() => void reload()}>Try again</Button>} /> : items === null ? <Skeleton className="h-56" /> : null;
  const moreButton = next ? <Button variant="outline" loading={busy} onClick={() => void more()}>Load more</Button> : null;
  return { items: items ?? [], placeholder, moreButton, reload };
}

export function Search({ label, onSearch }: { label: string; onSearch: (q: string) => void }) {
  const [q, setQ] = useState("");
  return (
    <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); onSearch(q.trim()); }}>
      <div className="w-full max-w-sm"><TextInput aria-label={label} placeholder={label} icon={MagnifyingGlass} value={q} onChange={(e) => setQ(e.target.value)} maxLength={80} /></div>
      <Button type="submit" variant="outline">Search</Button>
    </form>
  );
}

/** Filter chips: label -> value ("All" is undefined). */
export function Filter<T extends string>({ label, choices, value, onChange }: { label: string; choices: Record<string, T | undefined>; value: string; onChange: (v: string) => void }) {
  return <SegmentedControl label={label} options={Object.keys(choices)} value={value} onChange={onChange} />;
}

export interface FieldDef {
  name: string;
  label: string;
  type?: "text" | "textarea" | "number" | "money" | "date" | "datetime" | "select" | "checkbox";
  options?: { value: string; label: string }[];
  required?: boolean;
  hint?: string;
  value?: string | boolean;
}

export type FormValues = Record<string, string | boolean>;

/**
 * One dialog for every admin form and every "are you sure": fields (may be none), a clear title and
 * one button. It stays open when the server refuses, so nothing typed is lost.
 */
export function FormDialog({ open, title, text, fields = [], submit, onSubmit, onClose }: {
  open: boolean;
  title: string;
  text?: string;
  fields?: FieldDef[];
  submit: string;
  onSubmit: (values: FormValues) => Promise<unknown>;
  onClose: () => void;
}) {
  const [values, setValues] = useState<FormValues>({});
  const { busy, run } = useAction();
  useEffect(() => {
    if (open) setValues(Object.fromEntries(fields.map((f) => [f.name, f.value ?? (f.type === "checkbox" ? false : "")])));
    // the fields are read when the dialog opens
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);
  const set = (name: string, value: string | boolean) => setValues((v) => ({ ...v, [name]: value }));
  const missing = fields.some((f) => f.required && String(values[f.name] ?? "").trim() === "");
  return (
    <Modal open={open} onOpenChange={(o) => !o && onClose()} title={title}>
      <form noValidate className="grid max-h-[70vh] gap-4 overflow-y-auto p-0.5" onSubmit={(e) => {
        e.preventDefault();
        if (missing) return;
        void run("save", () => onSubmit(values), "Done").then((ok) => ok && onClose());
      }}>
        {text && <p className="text-sm text-muted">{text}</p>}
        {fields.map((f) => {
          const value = String(values[f.name] ?? "");
          if (f.type === "checkbox") return <Checkbox key={f.name} label={f.label} checked={Boolean(values[f.name])} onChange={(e) => set(f.name, e.target.checked)} />;
          if (f.type === "select") return <Select key={f.name} label={f.label} required={f.required} hint={f.hint} value={value} onValueChange={(v) => set(f.name, v)} options={f.options ?? []} />;
          if (f.type === "textarea") return <TextArea key={f.name} label={f.label} required={f.required} hint={f.hint} maxLength={2000} value={value} onChange={(e) => set(f.name, e.target.value)} />;
          return (
            <TextInput key={f.name} label={f.label} required={f.required} hint={f.hint} value={value}
              type={f.type === "datetime" ? "datetime-local" : f.type === "date" ? "date" : "text"} inputMode={f.type === "number" || f.type === "money" ? "decimal" : undefined}
              onChange={(e) => set(f.name, e.target.value)} />
          );
        })}
        <div className="flex justify-end gap-3 pt-1">
          <Button type="button" variant="outline" onClick={onClose}>Close</Button>
          <Button type="submit" loading={busy === "save"} disabled={missing || busy !== null}>{submit}</Button>
        </div>
      </form>
    </Modal>
  );
}

/** Keeps which dialog is open. `ask({...})` opens one; render `dialog` once in the screen. */
export function useDialog() {
  const [current, setCurrent] = useState<Omit<React.ComponentProps<typeof FormDialog>, "open" | "onClose"> | null>(null);
  const [open, setOpen] = useState(false);
  const ask = (props: NonNullable<typeof current>) => { setCurrent(props); setOpen(true); };
  const dialog = current ? <FormDialog key={current.title} {...current} open={open} onClose={() => setOpen(false)} /> : null;
  return { ask, dialog };
}

/* ---------- values a form gives -> values the API wants ---------- */
export const text = (v: FormValues, name: string) => String(v[name] ?? "").trim();
export const optional = (v: FormValues, name: string) => text(v, name) || null;
export const whole = (v: FormValues, name: string) => {
  const n = Number(text(v, name));
  if (!Number.isInteger(n)) throw new Error(`Enter a whole number for ${name.replace(/_/g, " ")}`);
  return n;
};
export const money = (v: FormValues, name: string) => {
  const n = amount(text(v, name));
  if (n === null) throw new Error(`Enter an amount in Taka for ${name.replace(/_/g, " ")}`);
  return n;
};
export const optionalDate = (v: FormValues, name: string) => (text(v, name) ? new Date(text(v, name)).toISOString() : null);
export const localDate = (iso: string | null | undefined) => {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
};
