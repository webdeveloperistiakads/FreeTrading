"use client";

import { useCallback, useState } from "react";
import {
  getPage, getProduct, listBanners, listCoupons, listPages, listProducts, listSales, listSections, removeBanner, removeSection,
  saveBanner, saveCoupon, savePage, saveSale, saveSection, stopCoupon, stopSale, type Banner, type Coupon, type FlashSale, type Section,
} from "@/lib/api/admin";
import { Select, TextArea, TextInput } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { Card, PageHead, useAction, useLoad } from "@/components/seller/parts";
import { Chip, Table, localDate, money, optional, optionalDate, text, tk, useDialog, when, whole, type FieldDef, type FormValues } from "./kit";

/* ---------------------------------------------------------------- vouchers and flash sales */
const couponFields = (c?: Coupon): FieldDef[] => [
  { name: "code", label: "Code", required: true, value: c?.code },
  { name: "type", label: "Kind", type: "select", value: c?.type ?? "percent", options: [{ value: "percent", label: "Percent off" }, { value: "fixed", label: "Taka off" }] },
  { name: "value", label: "Value (percent, or Taka)", type: "number", required: true, value: c ? String(c.type === "percent" ? c.value : c.value / 100) : "" },
  { name: "min", label: "Smallest order (Tk)", type: "money", required: true, value: c ? String(c.min_order_poisha / 100) : "0" },
  { name: "max", label: "Largest discount (Tk)", type: "money", value: c?.max_discount_poisha ? String(c.max_discount_poisha / 100) : "" },
  { name: "usage_limit", label: "Total uses", type: "number", hint: "Empty: no limit", value: c?.usage_limit ? String(c.usage_limit) : "" },
  { name: "per_user_limit", label: "Uses per customer", type: "number", required: true, value: String(c?.per_user_limit ?? 1) },
  { name: "starts_at", label: "Starts", type: "datetime", value: localDate(c?.starts_at) },
  { name: "ends_at", label: "Ends", type: "datetime", value: localDate(c?.ends_at) },
  { name: "is_active", label: "Active", type: "checkbox", value: c?.is_active ?? true },
];
const couponBody = (v: FormValues, c?: Coupon) => {
  const percent = text(v, "type") === "percent";
  return {
    code: text(v, "code"),
    type: text(v, "type") as "percent" | "fixed",
    value: percent ? whole(v, "value") : money(v, "value"),
    min_order_poisha: money(v, "min"),
    max_discount_poisha: optional(v, "max") === null ? null : money(v, "max"),
    usage_limit: optional(v, "usage_limit") === null ? null : whole(v, "usage_limit"),
    per_user_limit: whole(v, "per_user_limit"),
    starts_at: optionalDate(v, "starts_at"),
    ends_at: optionalDate(v, "ends_at"),
    seller_id: c?.seller_id ?? null,
    is_active: Boolean(v.is_active),
  };
};

interface SaleItem { variant_id: string; label: string; price: string; stock: string; per_user: string; sold: number }

function SaleEditor({ sale, onDone }: { sale: FlashSale | "new"; onDone: () => Promise<void> }) {
  const old = sale === "new" ? null : sale;
  const [title, setTitle] = useState(old?.title ?? "");
  const [starts, setStarts] = useState(localDate(old?.starts_at ?? new Date().toISOString()));
  const [ends, setEnds] = useState(localDate(old?.ends_at ?? new Date(Date.now() + 86_400_000).toISOString()));
  const [items, setItems] = useState<SaleItem[]>(() => (old?.items ?? []).map((i) => ({ variant_id: i.variant_id, label: `Variant ${i.variant_id.slice(0, 8)}`, price: String(i.sale_price_poisha / 100), stock: String(i.stock_limit), per_user: String(i.per_user_limit ?? 3), sold: i.sold })));
  const [q, setQ] = useState("");
  const [found, setFound] = useState<{ value: string; label: string }[]>([]);
  const { busy, run } = useAction();

  const search = () => void run("search", async () => {
    const products = await listProducts("active", q);
    const details = await Promise.all(products.items.slice(0, 8).map((p) => getProduct(p.id)));
    setFound(details.flatMap((p) => p.variants.map((v) => ({ value: v.id, label: `${p.name} · ${v.name} · ${tk(v.price_poisha)}` }))));
  });
  const add = (id: string) => {
    const option = found.find((o) => o.value === id);
    if (option && !items.some((i) => i.variant_id === id)) setItems((list) => [...list, { variant_id: id, label: option.label, price: "", stock: "10", per_user: "3", sold: 0 }]);
  };
  const change = (id: string, key: "price" | "stock" | "per_user", value: string) => setItems((list) => list.map((i) => (i.variant_id === id ? { ...i, [key]: value } : i)));
  const save = () => void run("save", async () => {
    await saveSale({
      title: title.trim(), starts_at: new Date(starts).toISOString(), ends_at: new Date(ends).toISOString(), is_active: true,
      items: items.map((i) => ({ variant_id: i.variant_id, sale_price_poisha: Math.round(Number(i.price) * 100), stock_limit: Number(i.stock), per_user_limit: Number(i.per_user) })),
    }, old?.id);
    await onDone();
  }, "Flash sale saved");

  return (
    <Card title={old ? `Change ${old.title}` : "New flash sale"}>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextInput label="Title" required value={title} onChange={(e) => setTitle(e.target.value)} />
        <TextInput label="Starts" type="datetime-local" value={starts} onChange={(e) => setStarts(e.target.value)} />
        <TextInput label="Ends" type="datetime-local" value={ends} onChange={(e) => setEnds(e.target.value)} />
      </div>
      <div className="flex flex-wrap items-end gap-2">
        <TextInput label="Find a product on sale" value={q} onChange={(e) => setQ(e.target.value)} />
        <Button type="button" variant="outline" loading={busy === "search"} onClick={search}>Find</Button>
        {found.length > 0 && <div className="min-w-[18rem]"><Select label="Add a variant" value="" onValueChange={add} options={found} placeholder="Choose" /></div>}
      </div>
      {items.map((i) => (
        <div key={i.variant_id} className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_8rem_7rem_7rem_auto]">
          <p className="self-center text-sm">{i.label}<span className="block text-xs text-muted">{i.sold} sold</span></p>
          <TextInput label="Sale price (Tk)" value={i.price} onChange={(e) => change(i.variant_id, "price", e.target.value)} />
          <TextInput label="Units" value={i.stock} onChange={(e) => change(i.variant_id, "stock", e.target.value)} />
          <TextInput label="Per person" value={i.per_user} onChange={(e) => change(i.variant_id, "per_user", e.target.value)} />
          <Button type="button" variant="ghost" size="sm" disabled={i.sold > 0} onClick={() => setItems((list) => list.filter((x) => x.variant_id !== i.variant_id))}>Remove</Button>
        </div>
      ))}
      <div className="flex gap-3">
        <Button loading={busy === "save"} disabled={title.trim().length < 2 || items.some((i) => !Number(i.price))} onClick={save}>Save flash sale</Button>
        <Button variant="ghost" onClick={() => void onDone()}>Close</Button>
      </div>
    </Card>
  );
}

export function Vouchers() {
  const coupons = useLoad(listCoupons);
  const sales = useLoad(listSales);
  const { ask, dialog } = useDialog();
  const [editing, setEditing] = useState<FlashSale | "new" | null>(null);
  const edit = (c?: Coupon) => ask({ title: c ? `Change ${c.code}` : "Add a voucher", submit: "Save voucher", fields: couponFields(c), onSubmit: async (v) => { await saveCoupon(couponBody(v, c), c?.id); await coupons.reload(); } });
  return (
    <>
      <PageHead title="Vouchers and flash sales" />
      <Card title="Vouchers">
        <Button size="sm" onClick={() => edit()}>Add a voucher</Button>
        {coupons.placeholder}
        {coupons.data && (
          <Table rows={coupons.data} rowKey={(c) => c.code} empty="No vouchers." columns={[
            { head: "Code", cell: (c) => <b>{c.code}</b> },
            { head: "Gives", cell: (c) => (c.type === "percent" ? `${c.value}% off` : `${tk(c.value)} off`) },
            { head: "Used", cell: (c) => `${c.used}${c.usage_limit ? ` of ${c.usage_limit}` : ""}` },
            { head: "Ends", cell: (c) => when(c.ends_at) },
            { head: "Status", cell: (c) => <Chip status={c.is_active ? "active" : "off"} /> },
            { head: "", cell: (c) => (
              <div className="flex justify-end gap-2">
                <Button size="sm" variant="outline" onClick={() => edit(c)}>Change</Button>
                {c.is_active && <Button size="sm" variant="ghost" onClick={() => ask({ title: `Switch off ${c.code}?`, submit: "Switch off", onSubmit: async () => { await stopCoupon(c.id); await coupons.reload(); } })}>Switch off</Button>}
              </div>
            ) },
          ]} />
        )}
      </Card>
      <Card title="Flash sales">
        <Button size="sm" onClick={() => setEditing("new")}>New flash sale</Button>
        {sales.placeholder}
        {sales.data && (
          <Table rows={sales.data} rowKey={(s) => s.id} empty="No flash sales." columns={[
            { head: "Title", cell: (s) => <b>{s.title}</b> },
            { head: "Starts", cell: (s) => when(s.starts_at) },
            { head: "Ends", cell: (s) => when(s.ends_at) },
            { head: "Items", cell: (s) => s.items.length },
            { head: "Status", cell: (s) => <Chip status={!s.is_active ? "off" : new Date(s.ends_at) < new Date() ? "ended" : "active"} /> },
            { head: "", cell: (s) => (
              <div className="flex justify-end gap-2">
                <Button size="sm" variant="outline" onClick={() => setEditing(s)}>Change</Button>
                {s.is_active && <Button size="sm" variant="ghost" onClick={() => ask({ title: `Stop ${s.title}?`, submit: "Stop sale", onSubmit: async () => { await stopSale(s.id); await sales.reload(); } })}>Stop</Button>}
              </div>
            ) },
          ]} />
        )}
      </Card>
      {editing && <SaleEditor key={editing === "new" ? "new" : editing.id} sale={editing} onDone={async () => { setEditing(null); await sales.reload(); }} />}
      {dialog}
    </>
  );
}

/* ---------------------------------------------------------------- banners and home sections */
const bannerFields = (b?: Banner): FieldDef[] => [
  { name: "placement", label: "Where", type: "select", value: b?.placement ?? "home_hero", options: [{ value: "home_hero", label: "Home, top" }, { value: "home_strip", label: "Home, strip" }, { value: "category_top", label: "Category top" }] },
  { name: "title", label: "Title", required: true, value: b?.title },
  { name: "subtitle", label: "Subtitle", value: b?.subtitle ?? "" },
  { name: "link", label: "Link", hint: "/flash-sale or a full https address", value: b?.link ?? "" },
  { name: "starts_at", label: "Starts", type: "datetime", value: localDate(b?.starts_at) },
  { name: "ends_at", label: "Ends", type: "datetime", value: localDate(b?.ends_at) },
  { name: "sort_order", label: "Order", type: "number", required: true, value: String(b?.sort_order ?? 0) },
  { name: "is_active", label: "Visible", type: "checkbox", value: b?.is_active ?? true },
];
const sectionFields = (s?: Section): FieldDef[] => [
  { name: "type", label: "Shows", type: "select", value: s?.type ?? "best_sellers", options: [{ value: "best_sellers", label: "Best sellers" }, { value: "new_arrivals", label: "New arrivals" }, { value: "category", label: "One category" }] },
  { name: "title", label: "Title", required: true, value: s?.title },
  { name: "category", label: "Category address name", hint: "Only for “One category”", value: s?.category ?? "" },
  { name: "limit", label: "How many products (1 to 24)", type: "number", required: true, value: String(s?.limit ?? 12) },
  { name: "sort_order", label: "Order", type: "number", required: true, value: String(s?.sort_order ?? 0) },
  { name: "is_active", label: "Visible", type: "checkbox", value: s?.is_active ?? true },
];

export function Banners() {
  const banners = useLoad(listBanners);
  const sections = useLoad(listSections);
  const { ask, dialog } = useDialog();
  const editBanner = (b?: Banner) => ask({
    title: b ? "Change banner" : "Add a banner", submit: "Save banner", fields: bannerFields(b),
    onSubmit: async (v) => {
      await saveBanner({ placement: text(v, "placement") as Banner["placement"], title: text(v, "title"), subtitle: optional(v, "subtitle"), link: optional(v, "link"), image_key: b?.image_key ?? null, extra: b?.extra ?? {}, starts_at: optionalDate(v, "starts_at"), ends_at: optionalDate(v, "ends_at"), sort_order: whole(v, "sort_order"), is_active: Boolean(v.is_active) }, b?.id);
      await banners.reload();
    },
  });
  const editSection = (s?: Section) => ask({
    title: s ? "Change section" : "Add a section", submit: "Save section", fields: sectionFields(s),
    onSubmit: async (v) => {
      await saveSection({ type: text(v, "type") as Section["type"], title: text(v, "title"), category: optional(v, "category"), limit: whole(v, "limit"), sort_order: whole(v, "sort_order"), is_active: Boolean(v.is_active) }, s?.id);
      await sections.reload();
    },
  });
  return (
    <>
      <PageHead title="Banners and homepage" text="Changes show on the site within a minute." />
      <Card title="Banners">
        <Button size="sm" onClick={() => editBanner()}>Add a banner</Button>
        {banners.placeholder}
        {banners.data && (
          <Table rows={banners.data} rowKey={(b) => b.id} empty="No banners." columns={[
            { head: "Title", cell: (b) => <b>{b.title}</b> },
            { head: "Where", cell: (b) => b.placement.replace(/_/g, " ") },
            { head: "Link", cell: (b) => b.link ?? "–" },
            { head: "Order", cell: (b) => b.sort_order },
            { head: "Status", cell: (b) => <Chip status={b.is_active ? "active" : "hidden"} /> },
            { head: "", cell: (b) => (
              <div className="flex justify-end gap-2">
                <Button size="sm" variant="outline" onClick={() => editBanner(b)}>Change</Button>
                <Button size="sm" variant="ghost" onClick={() => ask({ title: `Remove “${b.title}”?`, submit: "Remove", onSubmit: async () => { await removeBanner(b.id); await banners.reload(); } })}>Remove</Button>
              </div>
            ) },
          ]} />
        )}
      </Card>
      <Card title="Home page sections">
        <Button size="sm" onClick={() => editSection()}>Add a section</Button>
        {sections.placeholder}
        {sections.data && (
          <Table rows={sections.data} rowKey={(s) => s.id} empty="No sections." columns={[
            { head: "Title", cell: (s) => <b>{s.title}</b> },
            { head: "Shows", cell: (s) => (s.type === "category" ? `category: ${s.category}` : s.type.replace(/_/g, " ")) },
            { head: "Order", cell: (s) => s.sort_order },
            { head: "Status", cell: (s) => <Chip status={s.is_active ? "active" : "hidden"} /> },
            { head: "", cell: (s) => (
              <div className="flex justify-end gap-2">
                <Button size="sm" variant="outline" onClick={() => editSection(s)}>Change</Button>
                <Button size="sm" variant="ghost" onClick={() => ask({ title: `Remove “${s.title}”?`, submit: "Remove", onSubmit: async () => { await removeSection(s.id); await sections.reload(); } })}>Remove</Button>
              </div>
            ) },
          ]} />
        )}
      </Card>
      {dialog}
    </>
  );
}

/* ---------------------------------------------------------------- footer pages */
type Json = string | number | boolean | null | Json[] | { [k: string]: Json };

/** Every piece of text inside a page, with the way to it. */
function leaves(value: Json, path: (string | number)[] = []): { path: (string | number)[]; value: string }[] {
  if (typeof value === "string") return [{ path, value }];
  if (Array.isArray(value)) return value.flatMap((v, i) => leaves(v, [...path, i]));
  if (value && typeof value === "object") return Object.entries(value).flatMap(([k, v]) => leaves(v, [...path, k]));
  return [];
}

function changed(body: Json, path: (string | number)[], text: string): Json {
  if (path.length === 0) return text;
  const [head, ...rest] = path;
  if (Array.isArray(body)) return body.map((v, i) => (i === head ? changed(v, rest, text) : v));
  const record = body as Record<string, Json>;
  return { ...record, [head as string]: changed(record[head as string] as Json, rest, text) };
}

function PageEditor({ slug }: { slug: string }) {
  const { data, setData, placeholder } = useLoad(useCallback(() => getPage(slug), [slug]));
  const { busy, run } = useAction();
  if (!data) return <>{placeholder}</>;
  const fields = leaves(data.body as Json);
  return (
    <Card title={`/${slug}`} label="Page text">
      <TextInput label="Page title" required value={data.title} onChange={(e) => setData({ ...data, title: e.target.value })} />
      <div className="grid gap-3">
        {fields.map((f) => {
          const label = f.path.join(" › ");
          const set = (value: string) => setData({ ...data, body: changed(data.body as Json, f.path, value) as Record<string, unknown> });
          return f.value.length > 70
            ? <TextArea key={label} label={label} maxLength={5000} value={f.value} onChange={(e) => set(e.target.value)} />
            : <TextInput key={label} label={label} value={f.value} onChange={(e) => set(e.target.value)} />;
        })}
      </div>
      <Button loading={busy === "save"} disabled={data.title.trim().length < 2}
        onClick={() => void run("save", async () => setData(await savePage(slug, { title: data.title.trim(), body: data.body })), "Page saved")}>Save page</Button>
    </Card>
  );
}

export function Pages() {
  const { data, placeholder } = useLoad(listPages);
  const [slug, setSlug] = useState("");
  return (
    <>
      <PageHead title="Footer pages" text="Change the words. The layout of each page stays as designed." />
      {placeholder}
      {data && <div className="max-w-sm"><Select label="Page" value={slug} onValueChange={setSlug} placeholder="Choose a page" options={data.map((p) => ({ value: p.slug, label: `${p.title} (/${p.slug})` }))} /></div>}
      {slug && <PageEditor key={slug} slug={slug} />}
    </>
  );
}
