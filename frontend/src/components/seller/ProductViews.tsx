"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import {
  addProductPicture, addVariant, changeProduct, changeVariant, createProduct, deleteProduct, fetchSellerProduct, listProducts,
  removePicture, submitProduct, type ProductStatus, type SellerProduct, type SellerVariant,
} from "@/lib/api/seller";
import { fetchCategoryOptions, toPath } from "@/lib/api/catalog";
import { Checkbox, FilePick, Select, TextArea, TextInput } from "@/components/forms";
import { Button, ButtonLink } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { Photo } from "@/components/ui/photo";
import { EmptyState, SegmentedControl, StatusChip } from "@/components/ui/primitives";
import { useShop } from "./SellerShell";
import { Card, PageHead, ProductChip, fromPoisha, toPoisha, useAction, useLoad } from "./parts";

const FILTERS: Record<string, ProductStatus | undefined> = { All: undefined, Drafts: "draft", "In review": "pending_review", "On sale": "active", Rejected: "rejected" };

export function ProductsView() {
  const [filter, setFilter] = useState("All");
  const load = useCallback(() => listProducts(FILTERS[filter]), [filter]);
  const { data, setData, placeholder } = useLoad(load);
  const { busy, run } = useAction();
  const more = () => run("more", async () => {
    const next = await listProducts(FILTERS[filter], data!.next_cursor!);
    setData({ items: [...data!.items, ...next.items], next_cursor: next.next_cursor });
  });
  return (
    <>
      <PageHead title="Products" action={<ButtonLink href="/seller/products/new">Add a product</ButtonLink>} />
      <SegmentedControl label="Filter products" options={Object.keys(FILTERS)} value={filter} onChange={(v) => { setData(null); setFilter(v); }} />
      {placeholder}
      {data && (data.items.length === 0 ? <EmptyState title="No products here" body="Add your first product and send it for review." /> : (
        <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
          {data.items.map((p) => (
            <li key={p.id}>
              <Link href={`/seller/products/${p.id}`} className="flex items-center gap-4 p-4 hover:bg-page">
                <Photo src={toPath(p.image_url)} alt="" sizes="56px" className="size-14 shrink-0 rounded-lg" />
                <span className="min-w-0 flex-1">
                  <span className="line-clamp-1 font-semibold">{p.name}</span>
                  <span className="text-xs text-muted">{p.variant_count} variant{p.variant_count === 1 ? "" : "s"} · {p.stock_available} in stock</span>
                </span>
                <ProductChip status={p.status} />
                <b className="hidden w-24 text-right sm:block">{p.price_display}</b>
              </Link>
            </li>
          ))}
        </ul>
      ))}
      {data?.next_cursor && <Button variant="outline" loading={busy === "more"} onClick={() => void more()}>Load more</Button>}
    </>
  );
}

/** Category choices with their ids ("Home & kitchen › Cookware"). */
function useCategories() {
  const [options, setOptions] = useState<{ value: string; label: string; medicine: boolean }[]>([]);
  useEffect(() => {
    void fetchCategoryOptions().then(setOptions);
  }, []);
  return options;
}

interface Details {
  name: string;
  category_id: string;
  description: string;
  return_days: string;
  needs_prescription: boolean;
}

function DetailFields({ value, onChange }: { value: Details; onChange: (v: Details) => void }) {
  const categories = useCategories();
  const medicine = categories.find((c) => c.value === value.category_id)?.medicine;
  const set = <K extends keyof Details>(key: K, v: Details[K]) => onChange({ ...value, [key]: v });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <TextInput label="Product name" required maxLength={255} value={value.name} onChange={(e) => set("name", e.target.value)} />
      <Select label="Category" required value={value.category_id} onValueChange={(v) => set("category_id", v)} options={categories} placeholder="Choose a category" />
      <div className="sm:col-span-2"><TextArea label="Description" optional maxLength={5000} value={value.description} onChange={(e) => set("description", e.target.value)} /></div>
      <TextInput label="Return days" required inputMode="numeric" hint="0 to 30" value={value.return_days} onChange={(e) => set("return_days", e.target.value.replace(/\D/g, "").slice(0, 2))} />
      {medicine && <div className="sm:col-span-2"><Checkbox checked={value.needs_prescription} onChange={(e) => set("needs_prescription", e.target.checked)} label="This medicine needs a prescription" /></div>}
    </div>
  );
}

interface VariantDraft {
  name: string;
  price: string;
  old: string;
  stock: string;
  weight: string;
}
const NEW_VARIANT: VariantDraft = { name: "Standard", price: "", old: "", stock: "0", weight: "500" };

function VariantFields({ value, onChange, withStock }: { value: VariantDraft; onChange: (v: VariantDraft) => void; withStock: boolean }) {
  const set = (key: keyof VariantDraft) => (e: React.ChangeEvent<HTMLInputElement>) => onChange({ ...value, [key]: e.target.value });
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5 [&>*]:min-w-0">
      <TextInput label="Variant" required value={value.name} onChange={set("name")} />
      <TextInput label="Price (Tk)" required inputMode="decimal" value={value.price} onChange={set("price")} />
      <TextInput label="Old price" optional inputMode="decimal" value={value.old} onChange={set("old")} />
      {withStock && <TextInput label="Stock" inputMode="numeric" value={value.stock} onChange={set("stock")} />}
      <TextInput label="Weight (g)" inputMode="numeric" value={value.weight} onChange={set("weight")} />
    </div>
  );
}

const variantBody = (v: VariantDraft) => ({
  name: v.name.trim() || "Standard",
  price_poisha: toPoisha(v.price)!,
  compare_at_price_poisha: v.old.trim() ? toPoisha(v.old) : null,
  stock: Math.max(0, Math.floor(Number(v.stock) || 0)),
  weight_grams: Math.max(0, Math.floor(Number(v.weight) || 0)),
});

export function NewProductView() {
  const router = useRouter();
  const [details, setDetails] = useState<Details>({ name: "", category_id: "", description: "", return_days: "7", needs_prescription: false });
  const [variants, setVariants] = useState<VariantDraft[]>([NEW_VARIANT]);
  const { busy, run } = useAction();
  const ready = details.name.trim().length >= 3 && details.category_id && variants.every((v) => toPoisha(v.price));

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ready) return;
    await run("create", async () => {
      const made = await createProduct({
        name: details.name.trim(),
        category_id: details.category_id,
        description: details.description.trim(),
        return_days: Math.min(30, Number(details.return_days) || 0),
        needs_prescription: details.needs_prescription,
        cod: true,
        tint: "sand",
        variants: variants.map(variantBody),
      });
      router.push(`/seller/products/${made.id}`);
    }, "Saved as a draft. Add pictures, then send it for review.");
  };

  return (
    <>
      <PageHead title="Add a product" />
      <form onSubmit={save} noValidate className="space-y-6">
        <Card title="Details"><DetailFields value={details} onChange={setDetails} /></Card>
        <Card title="Variants">
          {variants.map((v, i) => (
            <div key={i} className="space-y-2">
              <VariantFields withStock value={v} onChange={(next) => setVariants((list) => list.map((x, j) => (j === i ? next : x)))} />
              {variants.length > 1 && <Button type="button" variant="ghost" size="sm" onClick={() => setVariants((list) => list.filter((_, j) => j !== i))}>Remove</Button>}
            </div>
          ))}
          <Button type="button" variant="outline" size="sm" disabled={variants.length >= 30} onClick={() => setVariants((list) => [...list, { ...NEW_VARIANT, name: "" }])}>Add another variant</Button>
        </Card>
        <Button type="submit" size="lg" loading={busy === "create"} disabled={!ready || busy !== null}>Save draft</Button>
      </form>
    </>
  );
}

function VariantRow({ productId, variant, onSaved }: { productId: string; variant: SellerVariant; onSaved: (p: SellerProduct) => void }) {
  const fromVariant = (v: SellerVariant): VariantDraft => ({ name: v.name, price: fromPoisha(v.price_poisha), old: fromPoisha(v.compare_at_price_poisha), stock: String(v.stock), weight: String(v.weight_grams) });
  const [draft, setDraft] = useState(() => fromVariant(variant));
  const { busy, run } = useAction();
  const save = (change: Parameters<typeof changeVariant>[2], ok: string) =>
    run("save", async () => {
      const product = await changeVariant(productId, variant.id, change);
      onSaved(product);
      const fresh = product.variants.find((v) => v.id === variant.id);
      if (fresh) setDraft(fromVariant(fresh));
    }, ok);
  // stock is changed on the Inventory page only
  const { name, price_poisha, compare_at_price_poisha, weight_grams } = variantBody(draft);
  const body = { name, price_poisha, compare_at_price_poisha, weight_grams };
  return (
    <div data-variant={variant.sku} className="space-y-3 rounded-card border border-line p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span>SKU {variant.sku} · {variant.stock} on the shelf, {variant.reserved} held for orders</span>
        {!variant.is_active && <StatusChip>Switched off</StatusChip>}
      </div>
      <VariantFields withStock={false} value={draft} onChange={setDraft} />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" loading={busy === "save"} disabled={!toPoisha(draft.price) || busy !== null} onClick={() => void save(body, "Variant saved")}>Save variant</Button>
        <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void save({ is_active: !variant.is_active }, variant.is_active ? "Switched off" : "Switched on")}>{variant.is_active ? "Switch off" : "Switch on"}</Button>
      </div>
    </div>
  );
}

export function EditProductView({ id }: { id: string }) {
  const router = useRouter();
  const { shop } = useShop();
  const load = useCallback(() => fetchSellerProduct(id), [id]);
  const { data: product, setData, reload, placeholder } = useLoad(load);
  const [details, setDetails] = useState<Details | null>(null);
  const [extra, setExtra] = useState<VariantDraft | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [picture, setPicture] = useState("");
  const { busy, run } = useAction();

  useEffect(() => {
    if (product && !details) setDetails({ name: product.name, category_id: product.category_id, description: product.description, return_days: String(product.return_days), needs_prescription: product.needs_prescription });
  }, [product, details]);

  if (!product || !details) return <><PageHead title="Product" />{placeholder}</>;
  const canSubmit = (product.status === "draft" || product.status === "rejected") && shop.status === "active";

  const upload = (file: File) => void run("picture", async () => {
    const before = product.images.length;
    await addProductPicture(id, file);
    setPicture(file.name);
    // the picture is resized in the background: look again a few times
    for (let i = 0; i < 10; i++) {
      await new Promise((r) => setTimeout(r, 1000));
      const fresh = await fetchSellerProduct(id);
      setData(fresh);
      if (fresh.images.length > before) break;
    }
  }, "Picture uploaded");

  return (
    <>
      <PageHead title={product.name} action={<div className="flex items-center gap-3"><ProductChip status={product.status} />{canSubmit && <Button loading={busy === "submit"} onClick={() => void run("submit", async () => setData(await submitProduct(id)), "Sent for review")}>Send for review</Button>}</div>} />
      {product.rejection_reason && <p role="alert" className="rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">Rejected: {product.rejection_reason}</p>}
      {product.status === "active" && <p className="text-sm text-muted">Changing the name, description, category or pictures takes the product off sale until it is reviewed again. Prices and stock do not.</p>}
      {shop.status !== "active" && product.status === "draft" && <p className="text-sm text-muted">You can send this for review once your shop is approved.</p>}
      <Card title="Details">
        <DetailFields value={details} onChange={setDetails} />
        <Button loading={busy === "save"} disabled={details.name.trim().length < 3 || busy !== null}
          onClick={() => void run("save", async () => setData(await changeProduct(id, { name: details.name.trim(), category_id: details.category_id, description: details.description, return_days: Math.min(30, Number(details.return_days) || 0), needs_prescription: details.needs_prescription })), "Saved")}>Save details</Button>
      </Card>
      <Card title="Pictures">
        {product.images.length > 0 && (
          <ul className="flex flex-wrap gap-3">
            {product.images.map((i) => (
              <li key={i.id} className="space-y-1 text-center">
                <Photo src={toPath(i.thumb_url)} alt={i.alt || product.name} sizes="96px" className="size-24 rounded-lg" />
                <Button variant="ghost" size="sm" onClick={() => void run(i.id, async () => setData(await removePicture(id, i.id)), "Removed")}>Remove</Button>
              </li>
            ))}
          </ul>
        )}
        <FilePick label="Add a picture" optional accept={["image/jpeg", "image/png", "image/webp"]} maxMB={5} file={picture} busy={busy === "picture"} done={Boolean(picture) && busy !== "picture"} onPick={upload} />
      </Card>
      <Card title="Variants">
        {product.variants.map((v) => <VariantRow key={v.id} productId={id} variant={v} onSaved={setData} />)}
        <p className="text-sm text-muted">Change stock on the <Link href="/seller/inventory" className="au-link">Inventory</Link> page.</p>
        {extra ? (
          <div className="space-y-3">
            <VariantFields withStock value={extra} onChange={setExtra} />
            <div className="flex gap-2">
              <Button size="sm" disabled={!toPoisha(extra.price) || busy !== null} onClick={() => void run("add", async () => { setData(await addVariant(id, variantBody(extra))); setExtra(null); }, "Variant added")}>Add variant</Button>
              <Button size="sm" variant="ghost" onClick={() => setExtra(null)}>Never mind</Button>
            </div>
          </div>
        ) : <Button variant="outline" size="sm" onClick={() => setExtra({ ...NEW_VARIANT, name: "" })}>Add another variant</Button>}
      </Card>
      <div className="flex gap-3">
        <ButtonLink href="/seller/products" variant="outline">Back to products</ButtonLink>
        <Button variant="ghost" onClick={() => setDeleting(true)}>Delete product</Button>
        <Button variant="ghost" onClick={() => void reload()}>Refresh</Button>
      </div>
      <Modal open={deleting} onOpenChange={setDeleting} title="Delete this product?">
        <p className="text-sm text-muted">It leaves the shop. Old orders keep their copy of it.</p>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="outline" onClick={() => setDeleting(false)}>Keep it</Button>
          <Button variant="dark" loading={busy === "delete"} onClick={() => void run("delete", async () => { await deleteProduct(id); router.push("/seller/products"); }, "Deleted")}>Delete</Button>
        </div>
      </Modal>
    </>
  );
}
