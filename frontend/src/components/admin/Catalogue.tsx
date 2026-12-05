"use client";

import { useCallback, useState } from "react";
import { Link } from "@/lib/view-transitions";
import {
  approveProduct, archiveProduct, getProduct, listBrands, listCategories, listProducts, rejectProduct, removeBrand, removeCategory,
  saveBrand, saveCategory, type Brand, type Category, type ProductDetail,
} from "@/lib/api/admin";
import { toPath } from "@/lib/api/catalog";
import { Button, ButtonLink } from "@/components/ui/button";
import { Photo } from "@/components/ui/photo";
import { adminLink } from "@/config/admin";
import { Card, PageHead, useAction, useLoad } from "@/components/seller/parts";
import { Chip, Filter, Search, Table, optional, text, tk, usePages, useDialog, when, whole, type FieldDef } from "./kit";

const TABS: Record<string, ProductDetail["status"] | undefined> = { "To review": "pending_review", "On sale": "active", Rejected: "rejected", "Off sale": "archived", Drafts: "draft", All: undefined };

export function ProductQueue() {
  const [tab, setTab] = useState("To review");
  const [q, setQ] = useState("");
  const load = useCallback((cursor?: string) => listProducts(TABS[tab], q, cursor), [tab, q]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Products" text="The review queue shows the longest waiting first." />
      <Filter label="Product status" choices={TABS} value={tab} onChange={setTab} />
      <Search label="Product name" onSearch={setQ} />
      {placeholder ?? (
        <Table rows={items} rowKey={(p) => p.slug} empty="Nothing here." columns={[
          { head: "", cell: (p) => <Photo src={toPath(p.image_url)} alt="" sizes="48px" className="size-12 rounded-lg" /> },
          { head: "Product", cell: (p) => <Link href={adminLink(`products/${p.id}`)} className="font-semibold text-brand">{p.name}</Link> },
          { head: "Shop", cell: (p) => p.shop_name },
          { head: "Price", cell: (p) => p.price_display },
          { head: "Changed", cell: (p) => when(p.updated_at) },
          { head: "Status", cell: (p) => <Chip status={p.status} /> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

export function ProductReview({ id }: { id: string }) {
  const { data: p, setData, placeholder } = useLoad(useCallback(() => getProduct(id), [id]));
  const { busy, run } = useAction();
  const { ask, dialog } = useDialog();
  if (!p) return <><PageHead title="Product" />{placeholder}</>;
  return (
    <>
      <PageHead title={p.name} text={`${p.category_name} · ${p.is_medicine ? "medicine" : "general"} · ${p.return_days} day return`} action={<Chip status={p.status} />} />
      <div className="flex flex-wrap gap-3">
        {p.status === "pending_review" && <Button loading={busy === "ok"} disabled={busy !== null} onClick={() => void run("ok", async () => setData(await approveProduct(id)), "Product is on sale")}>Approve product</Button>}
        {p.status === "pending_review" && <Button variant="outline" onClick={() => ask({ title: "Reject this product", submit: "Reject", fields: [{ name: "reason", label: "Reason (the shop sees this)", type: "textarea", required: true }], onSubmit: async (v) => setData(await rejectProduct(id, text(v, "reason"))) })}>Reject</Button>}
        {p.status !== "archived" && <Button variant="ghost" onClick={() => ask({ title: "Take this product off sale?", submit: "Archive", onSubmit: async () => setData(await archiveProduct(id)) })}>Archive</Button>}
        <ButtonLink href={adminLink("products")} variant="ghost">Back to products</ButtonLink>
      </div>
      {p.rejection_reason && <p className="rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">{p.rejection_reason}</p>}
      <Card title="Pictures">
        {p.images.length === 0 ? <p className="text-sm text-muted">No pictures.</p> : (
          <ul className="flex flex-wrap gap-3">{p.images.map((i) => <li key={i.id}><Photo src={toPath(i.url)} alt={i.alt || p.name} sizes="192px" className="size-48 rounded-lg" /></li>)}</ul>
        )}
      </Card>
      <Card title="Description">
        {/* the server removes everything but plain formatting before saving */}
        {p.description ? <div className="text-sm" dangerouslySetInnerHTML={{ __html: p.description }} /> : <p className="text-sm text-muted">No description.</p>}
        {p.attributes.length > 0 && <ul className="text-sm">{p.attributes.map((a) => <li key={a.name}><span className="text-muted">{a.name}:</span> {a.value}</li>)}</ul>}
      </Card>
      <Card title="Variants">
        <Table rows={p.variants} rowKey={(v) => v.id} columns={[
          { head: "Variant", cell: (v) => v.name },
          { head: "SKU", cell: (v) => v.sku },
          { head: "Price", cell: (v) => tk(v.price_poisha) },
          { head: "Stock", cell: (v) => v.stock },
        ]} />
      </Card>
      {dialog}
    </>
  );
}

export function CategoriesAndBrands() {
  const categories = useLoad(listCategories);
  const brands = useLoad(listBrands);
  const { ask, dialog } = useDialog();
  const parents = [{ value: "none", label: "No parent (top level)" }, ...(categories.data ?? []).map((c) => ({ value: c.id, label: c.name }))];

  const categoryFields = (c?: Category): FieldDef[] => [
    { name: "name", label: "Name", required: true, value: c?.name },
    { name: "slug", label: "Address name", required: true, hint: "Small letters and dashes", value: c?.slug },
    { name: "parent", label: "Parent", type: "select", options: parents.filter((o) => o.value !== c?.id), value: c?.parent_id ?? "none" },
    { name: "icon_key", label: "Icon name", value: c?.icon_key ?? "" },
    { name: "sort_order", label: "Order", type: "number", required: true, value: String(c?.sort_order ?? 0) },
    { name: "show_in_nav", label: "Show in the top menu", type: "checkbox", value: c?.show_in_nav ?? false },
    { name: "is_active", label: "Visible", type: "checkbox", value: c?.is_active ?? true },
  ];
  const editCategory = (c?: Category) => ask({
    title: c ? `Change ${c.name}` : "Add a category", submit: "Save category", fields: categoryFields(c),
    onSubmit: async (v) => {
      await saveCategory({ name: text(v, "name"), slug: text(v, "slug"), parent_id: text(v, "parent") === "none" ? null : text(v, "parent"), icon_key: optional(v, "icon_key"), image_key: c?.image_key ?? null, tint: c?.tint ?? "sand", show_in_nav: Boolean(v.show_in_nav), sort_order: whole(v, "sort_order"), is_active: Boolean(v.is_active) }, c?.id);
      await categories.reload();
    },
  });
  const editBrand = (b?: Brand) => ask({
    title: b ? `Change ${b.name}` : "Add a brand", submit: "Save brand",
    fields: [{ name: "name", label: "Name", required: true, value: b?.name }, { name: "slug", label: "Address name", required: true, value: b?.slug }],
    onSubmit: async (v) => { await saveBrand({ name: text(v, "name"), slug: text(v, "slug"), logo_key: b?.logo_key ?? null }, b?.id); await brands.reload(); },
  });

  return (
    <>
      <PageHead title="Categories and brands" />
      <Card title="Categories">
        <Button size="sm" onClick={() => editCategory()}>Add a category</Button>
        {categories.placeholder}
        {categories.data && (
          <Table rows={categories.data} rowKey={(c) => c.slug} columns={[
            { head: "Name", cell: (c) => <>{c.parent_id && <span className="text-muted">↳ </span>}{c.name}</> },
            { head: "Icon", cell: (c) => c.icon_key ?? "–" },
            { head: "Order", cell: (c) => c.sort_order },
            { head: "Products", cell: (c) => c.product_count },
            { head: "Status", cell: (c) => <Chip status={c.is_active ? "active" : "hidden"} /> },
            { head: "", cell: (c) => (
              <div className="flex justify-end gap-2">
                <Button size="sm" variant="outline" onClick={() => editCategory(c)}>Change</Button>
                {c.is_active && <Button size="sm" variant="ghost" onClick={() => ask({ title: `Hide ${c.name}?`, submit: "Hide", onSubmit: async () => { await removeCategory(c.id); await categories.reload(); } })}>Hide</Button>}
              </div>
            ) },
          ]} />
        )}
      </Card>
      <Card title="Brands">
        <Button size="sm" onClick={() => editBrand()}>Add a brand</Button>
        {brands.placeholder}
        {brands.data && (
          <Table rows={brands.data} rowKey={(b) => b.slug} empty="No brands." columns={[
            { head: "Name", cell: (b) => b.name },
            { head: "Products", cell: (b) => b.product_count },
            { head: "", cell: (b) => (
              <div className="flex justify-end gap-2">
                <Button size="sm" variant="outline" onClick={() => editBrand(b)}>Change</Button>
                <Button size="sm" variant="ghost" onClick={() => ask({ title: `Remove ${b.name}?`, submit: "Remove", onSubmit: async () => { await removeBrand(b.id); await brands.reload(); } })}>Remove</Button>
              </div>
            ) },
          ]} />
        )}
      </Card>
      {dialog}
    </>
  );
}
