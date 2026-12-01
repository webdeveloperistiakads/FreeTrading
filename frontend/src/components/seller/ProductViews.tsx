"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import {
  addProductPicture, addVariant, changeProduct, changeVariant, createProduct, deleteProduct, fetchSellerProduct, listProducts,
  removePicture, setStock, submitProduct, type ProductChange, type ProductSummary, type SellerProduct, type SellerVariant, type VariantChange,
} from "@/lib/api/seller";
import { fetchCategoryOptions } from "@/lib/api/catalog";
import { TextInput } from "@/components/forms";
import { Button, ButtonLink } from "@/components/ui/button";
import { Modal, useToast } from "@/components/ui/overlays";
import { EmptyState, StatusChip } from "@/components/ui/primitives";
import { useSiteInfo } from "@/components/site-info";
import { mapLimit, readPages } from "@/lib/seller/fetch";
import { countProducts, HIDDEN_REASON, isLow, PRODUCT_FILTERS, productPill, type ProductExtra, type ProductFilter } from "@/lib/seller/products";
import { useShop } from "./SellerShell";
import { ProductForm, productValues, type CategoryChoice, type Intent, type ProductValues } from "./ProductForm";
import { Card, PageHead, fromPoisha, toPoisha, useAction, useLoad } from "./parts";
import { ErrorState, FilterPills, Loading, Pill, Thumb } from "./ui";

/* ------------------------------------------------------------------ the list */

export function ProductsTable({ products, extras, onOpen }: { products: ProductSummary[]; extras: Record<string, ProductExtra>; onOpen: (id: string) => void }) {
  return (
    <div className="sc-table-box">
      <table className="sc-table">
        <thead>
          <tr>
            <th scope="col">Product</th>
            <th scope="col">SKU</th>
            <th scope="col" className="sc-num">Price</th>
            <th scope="col" className="sc-num">Stock</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {products.map((p) => {
            const extra = extras[p.id];
            const first = extra?.variants[0];
            return (
              <tr key={p.id} data-click data-row={p.id} onClick={() => onOpen(p.id)}>
                <td data-main data-label="Product">
                  <span className="flex min-w-0 items-center gap-3">
                    <Thumb url={p.image_url} />
                    <span className="min-w-0">
                      <a href={`/seller/products/${p.id}`} className="sc-open" onClick={(e) => { if (e.metaKey || e.ctrlKey || e.shiftKey) e.stopPropagation(); else e.preventDefault(); }}><span className="line-clamp-2">{p.name}</span>
                        <span className="text-xs font-normal text-muted">{extra?.category_name ?? "…"}</span>
                      </a>
                    </span>
                  </span>
                </td>
                <td data-label="SKU">{first ? <span className="break-all">{first.sku}{p.variant_count > 1 && <span className="block text-xs text-muted">+{p.variant_count - 1} more</span>}</span> : "…"}</td>
                <td data-label="Price" className="sc-num font-bold">{p.price_display}</td>
                <td data-label="Stock" className="sc-num">{isLow(p) ? <span data-low className="font-bold text-danger">{p.stock_available}<span className="sr-only"> (low)</span></span> : p.stock_available}</td>
                <td data-label="Status">
                  <span>
                    <Pill pill={productPill(p)} />
                    {HIDDEN_REASON[p.status] && <span className="mt-0.5 block text-xs text-muted">{HIDDEN_REASON[p.status]}</span>}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const PAGE = 20;
const loadProducts = () => readPages((cursor) => listProducts(undefined, cursor), { maxPages: 25 });

export function ProductsView() {
  const router = useRouter();
  const { data, error, reload } = useLoad(loadProducts);
  const [filter, setFilter] = useState<ProductFilter>("All");
  const [shown, setShown] = useState(PAGE);
  const [extras, setExtras] = useState<Record<string, ProductExtra>>({});
  const asked = useRef(new Set<string>());
  const matching = data ? data.items.filter(PRODUCT_FILTERS[filter]) : [];
  const visible = matching.slice(0, shown);
  const wanted = visible.map((p) => p.id).join(",");

  // The list does not carry category or SKU: read them for the rows on screen.
  useEffect(() => {
    const ids = wanted.split(",").filter((id) => id && !asked.current.has(id));
    ids.forEach((id) => asked.current.add(id));
    void mapLimit(ids, 4, async (id) => {
      try {
        const product = await fetchSellerProduct(id);
        setExtras((all) => ({ ...all, [id]: { category_name: product.category_name, variants: product.variants } }));
      } catch {
        asked.current.delete(id); // the row keeps its dots; asked again next time
      }
    });
  }, [wanted]);

  const counts = data ? countProducts(data.items) : undefined;
  return (
    <>
      <PageHead title="Products" text="Your products, their prices and stock." action={<ButtonLink href="/seller/products/new">Add a product</ButtonLink>} />
      {!data ? (error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Loading />) : data.items.length === 0 ? (
        <EmptyState title="Add your first product" body="Add it, then send it for review. Freya checks new products before they go live." action={<ButtonLink href="/seller/products/new">Add your first product</ButtonLink>} />
      ) : (
        <>
          <FilterPills label="Filter products" options={Object.keys(PRODUCT_FILTERS) as ProductFilter[]} value={filter} counts={data.next_cursor ? undefined : counts} onChange={(f) => { setFilter(f); setShown(PAGE); }} />
          {matching.length === 0 ? <EmptyState title="No products here" body="Try another filter." /> : <ProductsTable products={visible} extras={extras} onOpen={(id) => router.push(`/seller/products/${id}`)} />}
          {matching.length > shown && <Button variant="outline" onClick={() => setShown((n) => n + PAGE)}>Show more</Button>}
          {data.next_cursor && <p className="text-sm text-muted">Only your {data.items.length} newest products are listed here.</p>}
        </>
      )}
    </>
  );
}

/* ------------------------------------------------------------------ saving */

function useCategories() {
  const [options, setOptions] = useState<CategoryChoice[]>([]);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setError("");
    fetchCategoryOptions().then(setOptions, (e: Error) => setError(e.message));
  }, []);
  useEffect(load, [load]);
  return { options, error, load };
}

function useDelivery() {
  const site = useSiteInfo();
  return site.delivery_inside_poisha > 0 && site.delivery_outside_poisha > 0 ? { inside: site.delivery_inside_poisha, outside: site.delivery_outside_poisha } : null;
}

/** Sends the photos one after the other, so the first one stays the cover. */
async function sendPhotos(id: string, photos: File[], sent: (file: File) => void) {
  for (const file of photos) {
    const before = (await fetchSellerProduct(id)).images.length;
    await addProductPicture(id, file);
    sent(file);
    // the picture is resized in the background: wait (at most 10 s) until it is there
    for (let i = 0; i < 10; i++) {
      await new Promise((r) => setTimeout(r, 1000));
      if ((await fetchSellerProduct(id)).images.length > before) break;
    }
  }
}

const newVariant = (v: ProductValues) => ({
  sku: v.sku.trim() || null,
  name: v.variant_name.trim(),
  price_poisha: toPoisha(v.price)!,
  compare_at_price_poisha: v.old_price.trim() ? toPoisha(v.old_price) : null,
  stock: Number(v.stock),
  weight_grams: Number(v.weight),
});

export async function createFrom(values: ProductValues) {
  return createProduct({
    name: values.name.trim(),
    category_id: values.category_id,
    description: values.description.trim(),
    return_days: Number(values.return_days),
    needs_prescription: values.needs_prescription,
    cod: true,
    tint: "sand",
    variants: [newVariant(values)],
  });
}

/** Only what changed is sent: an unchanged name or description must not send a product back to review. */
export function changes(product: SellerProduct, values: ProductValues) {
  const before = productValues(product);
  const differs = (key: keyof ProductValues) => values[key] !== before[key];
  const details: ProductChange = {};
  if (differs("name")) details.name = values.name.trim();
  if (differs("category_id")) details.category_id = values.category_id;
  if (differs("description")) details.description = values.description;
  if (differs("return_days")) details.return_days = Number(values.return_days);
  if (differs("needs_prescription")) details.needs_prescription = values.needs_prescription;
  const variant: VariantChange = {};
  if (differs("sku") && values.sku.trim()) variant.sku = values.sku.trim();
  if (differs("variant_name")) variant.name = values.variant_name.trim();
  if (differs("price")) variant.price_poisha = toPoisha(values.price);
  if (differs("old_price")) variant.compare_at_price_poisha = values.old_price.trim() ? toPoisha(values.old_price) : null;
  if (differs("weight")) variant.weight_grams = Number(values.weight);
  return { details, variant, stock: differs("stock") ? Number(values.stock) : null };
}

export function NewProductView() {
  const router = useRouter();
  const { shop } = useShop();
  const categories = useCategories();
  const delivery = useDelivery();
  const push = useToast((s) => s.push);

  const save = async (intent: Intent, values: ProductValues, photos: File[], sent: (file: File) => void) => {
    const made = await createFrom(values);
    // From here the product exists: a later failure goes to its edit page, so it is never made twice.
    try {
      await sendPhotos(made.id, photos, sent);
      if (intent === "review") await submitProduct(made.id);
      push(intent === "review" ? "Sent for review" : "Saved as a draft");
    } catch (e) {
      push(`Saved as a draft, but not finished: ${(e as Error).message} Add the missing photos here.`, "error");
    }
    router.replace(`/seller/products/${made.id}`);
  };

  return (
    <>
      <PageHead title="Add a product" text="Fill it in, then submit it for review." action={<ButtonLink href="/seller/products" variant="outline">Back to products</ButtonLink>} />
      {categories.error ? <ErrorState message={categories.error} onRetry={categories.load} /> : (
        <ProductForm categories={categories.options} commissionBps={shop.commission_bps} delivery={delivery} shopApproved={shop.status === "active"} busy={false} onSave={save} />
      )}
    </>
  );
}

/* ------------------------------------------------------------------ the other variants */

function VariantRow({ productId, variant, onSaved }: { productId: string; variant: SellerVariant; onSaved: (p: SellerProduct) => void }) {
  const from = (v: SellerVariant) => ({ name: v.name, price: fromPoisha(v.price_poisha), stock: String(v.stock) });
  const [draft, setDraft] = useState(() => from(variant));
  const { busy, run } = useAction();
  const ready = draft.name.trim() && toPoisha(draft.price) && /^\d+$/.test(draft.stock);
  return (
    <div data-variant={variant.sku} className="space-y-3 rounded-card border border-line p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span className="break-all">SKU {variant.sku} · {variant.stock} on the shelf, {variant.reserved} held for orders</span>
        {!variant.is_active && <StatusChip>Switched off</StatusChip>}
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextInput label="Variant" required value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
        <TextInput label="Price (Tk)" required inputMode="decimal" value={draft.price} onChange={(e) => setDraft({ ...draft, price: e.target.value })} />
        <TextInput label="Stock" required inputMode="numeric" value={draft.stock} onChange={(e) => setDraft({ ...draft, stock: e.target.value.replace(/\D/g, "") })} />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button loading={busy === "save"} disabled={!ready || busy !== null} onClick={() => void run("save", async () => {
          let product = await changeVariant(productId, variant.id, { name: draft.name.trim(), price_poisha: toPoisha(draft.price) });
          if (Number(draft.stock) !== variant.stock) {
            await setStock(variant.id, Number(draft.stock), "manual");
            product = await fetchSellerProduct(productId);
          }
          onSaved(product);
        }, "Variant saved")}>Save variant</Button>
        <Button variant="ghost" disabled={busy !== null} onClick={() => void run("switch", async () => onSaved(await changeVariant(productId, variant.id, { is_active: !variant.is_active })), variant.is_active ? "Switched off" : "Switched on")}>{variant.is_active ? "Switch off" : "Switch on"}</Button>
      </div>
    </div>
  );
}

function Variants({ product, onSaved }: { product: SellerProduct; onSaved: (p: SellerProduct) => void }) {
  const [extra, setExtra] = useState<{ name: string; price: string; stock: string } | null>(null);
  const { busy, run } = useAction();
  const first = product.variants[0];
  const ready = extra && extra.name.trim() && toPoisha(extra.price) && /^\d+$/.test(extra.stock);
  return (
    <Card title="Other variants">
      <p className="text-sm text-muted">Sizes or colours with their own price and stock. The first variant is in the form above.</p>
      {first && product.variants.length > 1 && (
        <p className="flex flex-wrap items-center gap-3 text-sm">
          <span>First variant, {first.name}: {first.is_active ? "switched on" : "switched off"}</span>
          <Button variant="outline" disabled={busy !== null} onClick={() => void run("first", async () => onSaved(await changeVariant(product.id, first.id, { is_active: !first.is_active })), first.is_active ? "Switched off" : "Switched on")}>{first.is_active ? "Switch off" : "Switch on"}</Button>
        </p>
      )}
      {product.variants.slice(1).map((v) => <VariantRow key={`${v.id}-${v.price_poisha}-${v.stock}-${v.is_active}`} productId={product.id} variant={v} onSaved={onSaved} />)}
      {extra ? (
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-3">
            <TextInput label="Variant" required value={extra.name} onChange={(e) => setExtra({ ...extra, name: e.target.value })} />
            <TextInput label="Price (Tk)" required inputMode="decimal" value={extra.price} onChange={(e) => setExtra({ ...extra, price: e.target.value })} />
            <TextInput label="Stock" required inputMode="numeric" value={extra.stock} onChange={(e) => setExtra({ ...extra, stock: e.target.value.replace(/\D/g, "") })} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button loading={busy === "add"} disabled={!ready || busy !== null} onClick={() => void run("add", async () => {
              onSaved(await addVariant(product.id, { name: extra.name.trim(), price_poisha: toPoisha(extra.price)!, compare_at_price_poisha: null, stock: Number(extra.stock), weight_grams: product.variants[0]?.weight_grams ?? 0 }));
              setExtra(null);
            }, "Variant added")}>Add variant</Button>
            <Button variant="ghost" onClick={() => setExtra(null)}>Never mind</Button>
          </div>
        </div>
      ) : <Button variant="outline" onClick={() => setExtra({ name: "", price: "", stock: "0" })}>Add another variant</Button>}
    </Card>
  );
}

export function EditProductView({ id }: { id: string }) {
  const router = useRouter();
  const { shop } = useShop();
  const load = useCallback(() => fetchSellerProduct(id), [id]);
  const { data: product, setData, reload, error } = useLoad(load);
  const categories = useCategories();
  const delivery = useDelivery();
  const push = useToast((s) => s.push);
  const [deleting, setDeleting] = useState(false);
  const [version, setVersion] = useState(0);
  const { busy, run } = useAction();

  if (!product) return <><PageHead title="Product" />{error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Loading />}</>;

  const save = async (intent: Intent, values: ProductValues, photos: File[], sent: (file: File) => void) => {
    const { details, variant, stock } = changes(product, values);
    const first = product.variants[0]!;
    try {
      if (Object.keys(details).length) await changeProduct(id, details);
      if (Object.keys(variant).length) await changeVariant(id, first.id, variant);
      if (stock !== null) await setStock(first.id, stock, "manual");
      await sendPhotos(id, photos, sent);
      if (intent === "review") await submitProduct(id);
    } catch (e) {
      // part of it may be saved: show what the server has now, keep what was typed
      await reload();
      throw e;
    }
    setData(await fetchSellerProduct(id));
    setVersion((n) => n + 1);
    push(intent === "review" ? "Sent for review" : "Saved");
  };

  return (
    <>
      <PageHead title={product.name} text="Change the details, price, stock and photos." action={<><Pill pill={productPill(product)} />{HIDDEN_REASON[product.status] && <span className="text-sm text-muted">{HIDDEN_REASON[product.status]}</span>}<ButtonLink href="/seller/products" variant="outline">Back to products</ButtonLink></>} />
      {product.rejection_reason && <p role="alert" className="rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">Rejected: {product.rejection_reason}</p>}
      {categories.error ? <ErrorState message={categories.error} onRetry={categories.load} /> : (
        <ProductForm
          key={version}
          product={product}
          categories={categories.options}
          commissionBps={shop.commission_bps}
          delivery={delivery}
          shopApproved={shop.status === "active"}
          busy={busy !== null}
          onSave={save}
          onRemovePhoto={(imageId) => void run("photo", async () => setData(await removePicture(id, imageId)), "Photo removed")}
        />
      )}
      <Variants product={product} onSaved={(next) => setData(next)} />
      <p className="text-sm text-muted">Stock for every variant is also on the <Link href="/seller/inventory" className="au-link sc-link">Inventory</Link> page.</p>
      <div className="flex flex-wrap gap-3">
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
