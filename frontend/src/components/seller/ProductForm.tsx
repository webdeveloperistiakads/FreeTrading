"use client";

import { useRef, useState } from "react";
import { Controller, useWatch } from "react-hook-form";
import { Info, WarningCircle } from "@phosphor-icons/react";
import { z } from "zod";
import type { SellerProduct } from "@/lib/api/seller";
import { Button, Checkbox, FormActions, FormCard, FormGrid, PhotoGrid, Select, SubmitButton, TextArea, TextInput, useFormKit } from "@/components/forms";
import { toPath } from "@/lib/api/catalog";
import { tk } from "@/lib/seller/format";
import { earnings, MAX_PHOTOS, photoProblem } from "@/lib/seller/products";
import { fromPoisha, toPoisha } from "./parts";

const price = z.string().refine((v) => toPoisha(v) !== null, "Enter a price in Tk, for example 1250");
const whole = (max: number, what: string) => z.string().refine((v) => /^\d+$/.test(v.trim()) && Number(v) <= max, `Enter ${what} from 0 to ${max.toLocaleString("en-US")}`);

export const productSchema = z
  .object({
    name: z.string().trim().min(3, "Enter at least 3 letters").max(255),
    category_id: z.string().min(1, "Choose a category"),
    sku: z.string().trim().max(80, "At most 80 characters"),
    price,
    stock: whole(1_000_000, "a number"),
    description: z.string().max(20_000),
    variant_name: z.string().trim().min(1, "Name this variant").max(120),
    old_price: z.string(),
    weight: whole(100_000, "grams"),
    return_days: whole(30, "days"),
    needs_prescription: z.boolean(),
  })
  .refine((v) => !v.old_price.trim() || (toPoisha(v.old_price) ?? 0) > (toPoisha(v.price) ?? 0), { path: ["old_price"], message: "The old price must be higher than the price" });
export type ProductValues = z.infer<typeof productSchema>;
export type Intent = "draft" | "review";

export interface CategoryChoice {
  value: string;
  label: string;
  medicine: boolean;
}

/** The form's start: empty, or the product with its first variant. */
export function productValues(product?: SellerProduct): ProductValues {
  const v = product?.variants[0];
  return {
    name: product?.name ?? "",
    category_id: product?.category_id ?? "",
    sku: v?.sku ?? "",
    price: fromPoisha(v?.price_poisha),
    stock: String(v?.stock ?? 0),
    description: product?.description ?? "",
    variant_name: v?.name ?? "Standard",
    old_price: fromPoisha(v?.compare_at_price_poisha),
    weight: String(v?.weight_grams ?? 500),
    return_days: String(product?.return_days ?? 7),
    needs_prescription: product?.needs_prescription ?? false,
  };
}

export function EarningsCard({ priceText, commissionBps, delivery }: { priceText: string; commissionBps: number; delivery: { inside: number; outside: number } | null }) {
  const poisha = toPoisha(priceText);
  const sum = poisha === null ? null : earnings(poisha, commissionBps);
  return (
    <aside aria-label="Your earnings on this product" className="space-y-3 rounded-card border border-line bg-surface p-5">
      <h2 className="text-[1.125rem]">Your earnings on this product</h2>
      <dl aria-live="polite" className="space-y-2 text-sm">
        <div className="flex justify-between gap-3"><dt>Price</dt><dd data-earn="price" className="font-semibold">{sum ? tk(sum.price) : "–"}</dd></div>
        <div className="flex justify-between gap-3"><dt>Freya commission ({commissionBps / 100}%)</dt><dd data-earn="commission">{sum ? tk(-sum.commission) : "–"}</dd></div>
        <div className="flex justify-between gap-3">
          <dt>Delivery</dt>
          <dd className="text-right">Paid by the customer{delivery && <span className="block text-xs text-muted">{tk(delivery.inside)} in Dhaka, {tk(delivery.outside)} outside</span>}</dd>
        </div>
        <div className="flex justify-between gap-3 border-t border-line pt-3"><dt className="font-bold">You receive</dt><dd data-earn="receive" className="text-[1.35rem] font-extrabold text-success">{sum ? tk(sum.receive) : "–"}</dd></div>
      </dl>
      <p className="text-xs text-muted">For one unit at your shop&rsquo;s commission rate.</p>
    </aside>
  );
}

export interface ProductFormProps {
  product?: SellerProduct;
  categories: CategoryChoice[];
  commissionBps: number;
  delivery: { inside: number; outside: number } | null;
  /** Only an approved shop may send products for review. */
  shopApproved: boolean;
  busy: boolean;
  /** Throws to keep what was typed; the message is shown under the form. */
  onSave: (intent: Intent, values: ProductValues, photos: File[], sent: (file: File) => void) => Promise<void>;
  onRemovePhoto?: (id: string) => void;
  /** Saved photos can be moved: the first is the cover. */
  onMovePhoto?: (from: number, to: number) => void;
}

export function ProductForm({ product, categories, commissionBps, delivery, shopApproved, busy, onSave, onRemovePhoto, onMovePhoto }: ProductFormProps) {
  const [photos, setPhotos] = useState<File[]>([]);
  const [failure, setFailure] = useState("");
  const [pressed, setPressed] = useState<Intent>("draft");
  const intent = useRef<Intent>("draft");
  const { form, status, submit, err } = useFormKit<ProductValues>(productSchema, {
    defaultValues: productValues(product),
    delay: 0,
    onSubmit: async (values) => {
      setFailure("");
      try {
        await onSave(intent.current, values, photos, (file) => setPhotos((list) => list.filter((f) => f !== file)));
      } catch (e) {
        setFailure((e as Error).message);
        throw e;
      }
    },
  });
  const priceText = useWatch({ control: form.control, name: "price" });
  const categoryId = useWatch({ control: form.control, name: "category_id" });
  const medicine = categories.find((c) => c.value === categoryId)?.medicine;
  /** New, draft or rejected: it can still be sent for review. */
  const unsent = !product || product.status === "draft" || product.status === "rejected";
  const press = (next: Intent) => () => {
    intent.current = next;
    setPressed(next);
  };
  const locked = busy || status === "loading" || status === "success";
  /** An error inside the folded part must be seen: it opens. */
  const hiddenError = Boolean(err("variant_name") || err("old_price") || err("weight") || err("return_days"));
  const field = form.register;

  return (
    <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
      <form noValidate onSubmit={submit} className="min-w-0">
        <FormCard title="Product details" subtitle="New products are checked by Freya before they go live.">
          <FormGrid>
            <div className="ff-full"><TextInput label="Name" required maxLength={255} error={err("name")} {...field("name")} /></div>
            <Controller control={form.control} name="category_id" render={({ field: f }) => <Select label="Category" required value={f.value} onValueChange={f.onChange} options={categories} placeholder="Choose a category" error={err("category_id")} />} />
            <TextInput label="SKU" optional maxLength={80} hint={product ? "Your code for this item." : "Leave empty and we make one."} error={err("sku")} {...field("sku")} />
            <TextInput label="Price (Tk)" required inputMode="decimal" error={err("price")} {...field("price")} />
            <TextInput label="Stock" required inputMode="numeric" error={err("stock")} {...field("stock")} />
            <div className="ff-full"><Controller control={form.control} name="description" render={({ field: f }) => <TextArea label="Description" optional maxLength={20_000} value={f.value} onChange={f.onChange} onBlur={f.onBlur} error={err("description")} />} /></div>
            <div className="ff-full">
              <PhotoGrid
                label="Photos"
                optional
                hint="Up to 8. The first is the cover. Drag photos, or use the arrows, to put them in order."
                saved={product?.images.map((i) => ({ id: i.id, url: toPath(i.thumb_url) ?? i.thumb_url }))}
                onRemoveSaved={onRemovePhoto}
                onMoveSaved={onMovePhoto}
                files={photos}
                onChange={setPhotos}
                max={MAX_PHOTOS}
                check={photoProblem}
                disabled={locked}
              />
            </div>
            <details className="ff-full" open={hiddenError || undefined}>
              <summary className="flex min-h-11 cursor-pointer items-center text-sm font-bold">More options: variant name, old price, weight, return days</summary>
              <FormGrid className="pt-2">
                <TextInput label="Variant name" required maxLength={120} error={err("variant_name")} {...field("variant_name")} />
                <TextInput label="Old price (Tk)" optional inputMode="decimal" error={err("old_price")} {...field("old_price")} />
                <TextInput label="Weight (g)" inputMode="numeric" error={err("weight")} {...field("weight")} />
                <TextInput label="Return days" inputMode="numeric" hint="0 to 30" error={err("return_days")} {...field("return_days")} />
              </FormGrid>
            </details>
            {medicine && <div className="ff-full"><Checkbox label="This medicine needs a prescription" {...field("needs_prescription")} /></div>}
          </FormGrid>

          {product?.status === "active" && <p className="mt-4 flex items-start gap-2 text-sm text-muted"><Info size="1.1rem" className="mt-0.5 shrink-0" aria-hidden="true" />Changing the name, description, category or photos takes the product off sale until it is checked again. Price and stock do not.</p>}
          {unsent && !shopApproved && <p className="mt-4 flex items-start gap-2 text-sm text-muted"><Info size="1.1rem" className="mt-0.5 shrink-0" aria-hidden="true" />You can submit for review once your shop is approved. Save a draft until then.</p>}
          {failure && <p role="alert" className="mt-4 flex items-start gap-2 text-sm text-danger"><WarningCircle size="1.1rem" weight="fill" className="mt-0.5 shrink-0" aria-hidden="true" />{failure}</p>}

          <FormActions note="New products are checked by Freya before they go live.">
            {unsent ? (
              <div className="flex flex-wrap justify-end gap-3">
                <Button type="submit" onClick={press("draft")} disabled={locked}>{locked && pressed === "draft" ? "Saving…" : "Save draft"}</Button>
                <SubmitButton onClick={press("review")} status={pressed === "review" ? status : "idle"} disabled={!shopApproved || locked} labels={{ idle: "Submit for review", loading: "Sending…", success: "Sent" }} />
              </div>
            ) : (
              <SubmitButton onClick={press("draft")} status={status} disabled={busy} labels={{ idle: "Save changes", loading: "Saving…", success: "Saved" }} />
            )}
          </FormActions>
        </FormCard>
      </form>
      <div className="xl:sticky xl:top-6"><EarningsCard priceText={priceText} commissionBps={commissionBps} delivery={delivery} /></div>
    </div>
  );
}
