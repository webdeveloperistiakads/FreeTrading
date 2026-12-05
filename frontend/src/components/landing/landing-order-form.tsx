"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { DeviceMobile, House, User } from "@phosphor-icons/react";
import { useTransitionRouter } from "@/lib/view-transitions";
import { getDistricts } from "@/lib/api";
import { addCartItem, fetchCart, placeCheckoutOrder, quoteCheckout, updateCartItem } from "@/lib/api/cart";
import { requireAuth } from "@/lib/auth/gate";
import { useAuthStore } from "@/lib/auth/store";
import { addressIdFor, newIdempotencyKey, normalizeBdPhone } from "@/lib/place-order";
import { BD_PHONE, maxQty, zoneFee, zoneName, zoneOfDistrict } from "@/lib/pricing";
import { useCart } from "@/lib/stores";
import { Checkbox, Field, TextArea, TextInput } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { AreaCombobox, DistrictCombobox } from "@/components/ui/location-fields";
import { Money } from "@/components/ui/money";
import { QuantityStepper, RadioCard } from "@/components/ui/primitives";
import type { District, Product } from "@/types";

const schema = z.object({
  name: z.string().trim().min(2, "Enter your name"),
  phone: z.string().regex(BD_PHONE, "Enter a valid mobile number, like 01712345678"),
  district: z.string().min(1, "Choose a district"),
  area: z.string().min(1, "Choose an area"),
  address: z.string().trim().min(5, "Enter your house, road and landmark").max(255, "Keep the address under 255 characters"),
});
type Values = z.infer<typeof schema>;

/** The cart line of this variant, set to exactly this quantity. Returns its id. */
async function putInCart(variantId: string, qty: number): Promise<string> {
  const find = (items: Awaited<ReturnType<typeof fetchCart>>) => items.find((i) => i.variantId === variantId);
  const existing = find(await fetchCart());
  if (existing?.line) {
    if (existing.qty !== qty) await updateCartItem(existing.line.itemId, qty);
    return existing.line.itemId;
  }
  return find(await addCartItem(variantId, qty))!.line!.itemId;
}

function Labelled({ label, error, children }: { label: string; error?: string; children: React.ReactNode }) {
  const id = useId();
  return <Field id={id} label={label} required error={error}>{children}</Field>;
}

/**
 * The order form of a landing page. It orders through the same cart and checkout API as the shop:
 * puts the product in the cart, asks the server for the price, and places the order with an
 * Idempotency-Key. Only these lines are ordered; anything else in the cart stays there.
 */
export function LandingOrderForm({ product, extra, extraTitle }: { product: Product; extra: Product | null; extraTitle: string }) {
  const router = useTransitionRouter();
  const user = useAuthStore((s) => s.user);
  const [districts, setDistricts] = useState<District[]>([]);
  const [variantId, setVariantId] = useState(product.defaultVariantId);
  const [qty, setQty] = useState(1);
  const [withExtra, setWithExtra] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  /** The server's price, kept until the choices change. */
  const [server, setServer] = useState<{ key: string; subtotal: number; delivery: number; total: number } | null>(null);
  const key = useRef("");
  const inFlight = useRef(false);

  const { register, handleSubmit, watch, setValue, getValues, formState: { errors } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", phone: "", district: "Dhaka", area: "", address: "" },
  });

  useEffect(() => {
    key.current ||= newIdempotencyKey();
    void getDistricts().then(setDistricts);
  }, []);
  useEffect(() => {
    if (!user) return;
    if (!getValues("name")) setValue("name", user.name);
    if (!getValues("phone")) setValue("phone", normalizeBdPhone(user.phone));
  }, [user, getValues, setValue]);

  const districtName = watch("district");
  const area = watch("area");
  const district = districts.find((d) => d.name === districtName);
  const zone = zoneOfDistrict(districtName || "Dhaka");
  const extraId = withExtra ? extra?.defaultVariantId : undefined;
  const choices = [variantId, qty, extraId, districtName, area].join("|");
  const priced = server?.key === choices ? server : null;
  const subtotal = priced?.subtotal ?? product.price * qty + (extraId ? extra!.price : 0);
  const delivery = priced?.delivery ?? zoneFee(zone);
  const total = priced?.total ?? subtotal + delivery;

  const place = async (v: Values) => {
    if (!variantId || !district?.id) throw new Error("This product cannot be ordered right now. Please try again in a moment.");
    const itemIds = [await putInCart(variantId, qty)];
    if (extraId) itemIds.push(await putInCart(extraId, 1));
    const upazila = district.upazilaIds?.[v.area] ?? null;
    const quote = await quoteCheckout({ address: { district_id: district.id, upazila_id: upazila, area: v.area }, item_ids: itemIds });
    const blocking = quote.problems.find((p) => p.blocking);
    if (blocking) throw new Error(blocking.message);
    const quoted = { key: choices, subtotal: quote.subtotal_poisha / 100, delivery: quote.delivery_fee_poisha / 100, total: quote.total_poisha / 100 };
    // Never charge a total the shopper has not seen.
    if (Math.round(total * 100) !== quote.total_poisha) {
      setServer(quoted);
      throw new Error("The total has changed. Check it below, then press Confirm order again.");
    }
    const order = await placeCheckoutOrder(
      { address_id: await addressIdFor(v, district), payment_method: "cod", expected_total_poisha: quote.total_poisha, item_ids: itemIds },
      key.current,
    );
    router.push(`/order/success/${encodeURIComponent(order.order_number)}`);
  };

  const submit = handleSubmit(async (v) => {
    setPlacing(true);
    setProblem(null);
    try {
      await place(v);
    } catch (error) {
      setProblem((error as Error).message);
      setPlacing(false);
      inFlight.current = false;
    } finally {
      void useCart.getState().load();
    }
  }, () => {
    inFlight.current = false;
  });
  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    // Guests log in first, in a pop-up over this page; what they typed stays.
    if (!requireAuth({ type: "order" })) return;
    if (inFlight.current) return; // a second click before the button is disabled
    inFlight.current = true;
    void submit(e);
  };

  return (
    <form onSubmit={onSubmit} noValidate className="mt-5 space-y-4">
      <TextInput label="Your name" required icon={User} autoComplete="name" placeholder="Your full name" error={errors.name?.message} {...register("name")} />
      <TextInput label="Mobile number" required icon={DeviceMobile} inputMode="tel" autoComplete="tel" placeholder="01XXXXXXXXX" error={errors.phone?.message} {...register("phone", { setValueAs: (x: string) => normalizeBdPhone(x ?? "") })} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Labelled label="District" error={errors.district?.message}>
          <DistrictCombobox
            districts={districts}
            value={districtName}
            onValueChange={(d) => {
              setValue("district", d, { shouldValidate: true });
              setValue("area", "");
            }}
          />
        </Labelled>
        <Labelled label="Area / thana" error={errors.area?.message}>
          <AreaCombobox areas={district?.areas ?? []} value={area} onValueChange={(a) => setValue("area", a, { shouldValidate: true })} disabled={!district} />
        </Labelled>
      </div>
      <TextArea label="House, road and landmark" required icon={House} maxLength={255} autoComplete="street-address" placeholder="House, road, landmark" error={errors.address?.message} {...register("address")} />
      {product.variants && product.variants.length > 1 && (
        <div role="radiogroup" aria-label="Colour" className="grid gap-3 sm:grid-cols-3">
          {product.variants.map((x) => <RadioCard key={x.id} selected={variantId === x.id} onSelect={() => setVariantId(x.id)} title={x.label} />)}
        </div>
      )}
      <div className="flex items-center justify-between"><span className="text-sm font-medium">Quantity</span><QuantityStepper value={qty} onChange={setQty} max={Math.max(1, maxQty(product))} /></div>
      {extra?.defaultVariantId && (
        <div className="rounded-card border-2 border-dashed border-brand/50 p-4 text-sm"><Checkbox checked={withExtra} onChange={(e) => setWithExtra(e.target.checked)} label={<b>{extraTitle} for <Money amount={extra.price} /></b>} /></div>
      )}
      <dl className="space-y-1.5 rounded-card bg-page p-4 text-sm">
        <div className="flex justify-between"><dt className="text-muted">Product price</dt><dd><Money amount={subtotal} /></dd></div>
        <div className="flex justify-between"><dt className="text-muted">Delivery charge · {zoneName(zone)}</dt><dd><Money amount={delivery} /></dd></div>
        <div className="flex justify-between border-t border-line pt-2 text-base font-bold"><dt>Total (pay on delivery)</dt><dd><Money amount={total} className="text-brand" /></dd></div>
      </dl>
      {problem && <p role="alert" className="text-sm font-semibold text-danger">{problem}</p>}
      <Button type="submit" size="lg" className="h-14 w-full text-lg" loading={placing} disabled={placing}>Confirm order</Button>
      <p className="text-center text-[0.8125rem] text-muted">We&apos;ll confirm your order by phone or OTP. It&apos;s handed to the courier within 48 hours.</p>
    </form>
  );
}
