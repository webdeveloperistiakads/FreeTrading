"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useTransitionRouter } from "@/lib/view-transitions";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { getDistricts, getSellers } from "@/lib/api";
import { createAddress, listAddresses, placeCheckoutOrder, quoteCheckout, type AddressOut, type QuoteIn, type QuoteOut } from "@/lib/api/cart";
import { ApiError } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/AuthProvider";
import { BD_PHONE, splitParcels, zoneName, type Zone } from "@/lib/pricing";
import { cartSettled, lineKey, useCart, useDeliveryZone, useLocation } from "@/lib/stores";
import { useCartLines } from "@/lib/use-cart-lines";
import { useQuote } from "@/lib/use-quote";
import { Money } from "@/components/ui/money";
import { LogoLoader } from "@/components/ui/logo-loader";
import { AreaCombobox, DistrictCombobox } from "@/components/ui/location-fields";
import { AnimatedMoney } from "@/components/ui/animated-money";
import { DeliveryAreaSelect } from "@/components/checkout/DeliveryAreaSelect";
import { Button, ButtonLink } from "@/components/ui/button";
import { EmptyState, RadioCard, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlays";
import { FeatureIcon, SealCheck, ArrowCounterClockwise, Check, WarningCircle } from "@/components/ui/icons";
import { ParcelList } from "@/components/checkout/parcel-list";
import type { District, Seller } from "@/types";
import { Field as KitField, PhoneInput, TextArea, TextInput } from "@/components/forms";
import { House, Ticket, User } from "@phosphor-icons/react";

const schema = z.object({
  name: z.string().trim().min(2, "Enter your full name"),
  phone: z.string().regex(BD_PHONE, "Enter a valid Bangladesh mobile number, like 1712345678"),
  district: z.string().min(1, "Choose a district"),
  area: z.string().min(1, "Choose an area"),
  address: z.string().trim().min(5, "Enter your house, road and landmark").max(255, "Keep the address under 255 characters"),
});
type FormValues = z.infer<typeof schema>;


/** Any typed, pasted or autofilled form (+8801712345678, 8801712345678, 01712345678, 1712345678) becomes 01712345678. */
export function normalizeBdPhone(raw: string): string {
  let d = raw.replace(/\D/g, "");
  if (d.startsWith("880")) d = d.slice(3);
  if (d.startsWith("0")) d = d.slice(1);
  d = d.slice(0, 10);
  return d ? "0" + d : "";
}

/** One value per checkout page load: sending it again never places a second order. */
const newKey = () => globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;

/** The saved address that is exactly what was typed, or a new one. */
async function addressIdFor(v: FormValues, district: District): Promise<string> {
  const upazila = district.upazilaIds?.[v.area] ?? null;
  const name = v.name.trim().replace(/\s+/g, " ");
  const same = (a: AddressOut) =>
    a.recipient_name === name && normalizeBdPhone(a.phone) === v.phone && a.district_id === district.id &&
    (a.upazila_id ?? null) === upazila && a.area === v.area && a.address_line === v.address.trim();
  const found = (await listAddresses()).find(same);
  if (found) return found.id;
  const made = await createAddress({
    label: "Home",
    recipient_name: name,
    phone: v.phone,
    division_id: district.divisionId!,
    district_id: district.id!,
    upazila_id: upazila,
    area: v.area,
    address_line: v.address.trim(),
    is_default: false,
  });
  return made.id;
}

function Field({ label, error, children }: { label: string; error?: string; children: React.ReactNode }) {
  const id = useId();
  return <KitField id={id} label={label} required error={error}>{children}</KitField>;
}

const taka = (poisha: number) => poisha / 100;

export function CheckoutView() {
  const router = useTransitionRouter();
  const { user } = useAuth();
  const { lines: allLines, ready } = useCartLines();
  const unselected = useCart((s) => s.unselected);
  const voucher = useCart((s) => s.voucher);
  const setVoucher = useCart((s) => s.setVoucher);
  const removeLine = useCart((s) => s.remove);
  // Only the items ticked in the cart are checked out.
  const lines = useMemo(() => allLines.filter((l) => !unselected.includes(lineKey(l.item))), [allLines, unselected]);
  const loc = useLocation();
  const push = useToast((s) => s.push);
  const [districts, setDistricts] = useState<District[]>([]);
  const [sellers, setSellers] = useState<Seller[]>([]);
  const [mounted, setMounted] = useState(false);
  const [voucherInput, setVoucherInput] = useState("");
  const [voucherMsg, setVoucherMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [checking, setChecking] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [placed, setPlaced] = useState(false);
  const key = useRef("");
  const inFlight = useRef(false);

  const { register, handleSubmit, watch, setValue, trigger, getValues, formState: { errors, dirtyFields } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", phone: "", district: "Dhaka", area: "", address: "" },
  });

  useEffect(() => {
    key.current ||= newKey();
    setMounted(true);
    void getDistricts().then(setDistricts);
    void getSellers().then(setSellers);
  }, []);
  useEffect(() => {
    if (mounted) {
      setValue("district", loc.district);
      setValue("area", loc.area);
    }
  }, [mounted, loc.district, loc.area, setValue]);

  // Fill the form from the default saved address (or the account), unless the shopper already typed.
  const filled = useRef(false);
  useEffect(() => {
    if (!user || !districts.length || filled.current) return;
    filled.current = true;
    void listAddresses().catch(() => [] as AddressOut[]).then((saved) => {
      const a = saved.find((x) => x.is_default) ?? saved[0];
      const fill = (field: keyof FormValues, value: string) => {
        if (!getValues(field) || !(field in dirtyFields)) setValue(field, value);
      };
      fill("name", a?.recipient_name ?? user.name);
      fill("phone", normalizeBdPhone(a?.phone ?? user.phone));
      const district = a && districts.find((d) => d.id === a.district_id);
      if (a && district) {
        setValue("district", district.name);
        setValue("area", a.area);
        fill("address", a.address_line);
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, districts]);

  const districtName = watch("district");
  const area = watch("area");
  const district = districts.find((d) => d.name === districtName);
  const areas = district?.areas ?? [];

  const [storedZone, setZone] = useDeliveryZone();
  const itemIds = lines.map((l) => l.item.line!.itemId);
  const request: QuoteIn | null = mounted && ready && itemIds.length
    ? {
        address: district?.id
          ? { district_id: district.id, upazila_id: district.upazilaIds?.[area] ?? null, area }
          : { area: "", delivery_zone: storedZone === "inside" ? "inside_dhaka" : "outside_dhaka" },
        coupon_code: voucher,
        item_ids: itemIds,
      }
    : null;
  const { quote, error: quoteError, replace, refresh } = useQuote(request, lines.map((l) => `${l.item.line!.itemId}:${l.item.qty}`).join(","));
  // The address decides the delivery zone; the picker shows it.
  const zone: Zone = quote ? (quote.delivery_zone === "inside_dhaka" ? "inside" : "outside") : storedZone;
  useEffect(() => {
    if (quote) setZone(quote.delivery_zone === "inside_dhaka" ? "inside" : "outside");
  }, [quote, setZone]);
  const pickZone = (next: Zone) => {
    if (next === "inside" && districtName !== "Dhaka") {
      setValue("district", "Dhaka");
      setValue("area", districts.find((d) => d.name === "Dhaka")?.areas[0] ?? "");
    }
    if (next === "outside" && quote?.delivery_zone === "inside_dhaka") {
      setValue("district", "");
      setValue("area", "");
    }
  };

  const parcels = useMemo(() => splitParcels(lines, zone), [lines, zone]);
  const itemCount = lines.reduce((n, l) => n + l.item.qty, 0);
  const subtotal = quote ? taka(quote.subtotal_poisha) : parcels.reduce((s, p) => s + p.subtotal, 0);
  const blocking = quote?.problems.filter((p) => p.blocking) ?? [];
  const priceNotes = quote?.problems.filter((p) => p.code === "price_changed") ?? [];

  const onApply = async () => {
    const code = voucherInput.trim();
    if (!code || !request) return;
    setChecking(true);
    try {
      const coupon = (await quoteCheckout({ ...request, coupon_code: code })).coupon;
      const ok = Boolean(coupon?.applied);
      const text = coupon?.message ?? "That voucher code is not valid.";
      setVoucher(ok ? coupon!.code : null);
      setVoucherMsg({ ok, text });
      push(text, ok ? undefined : "error");
    } catch (error) {
      setVoucherMsg({ ok: false, text: (error as Error).message });
    }
    setChecking(false);
  };

  const place = async (v: FormValues) => {
    if (!district?.id) {
      push("We could not load the delivery areas. Check your connection and reload the page.", "error");
      return;
    }
    if (!quote) {
      push(quoteError ?? "Still checking the price. Try again in a moment.", "error");
      if (quoteError) refresh();
      return;
    }
    if (blocking.length) {
      push(blocking[0]!.message, "error");
      document.getElementById("checkout-problems")?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    await cartSettled();
    const addressId = await addressIdFor(v, district);
    const order = await placeCheckoutOrder(
      { address_id: addressId, coupon_code: quote.coupon?.applied ? quote.coupon.code : null, expected_total_poisha: quote.total_poisha, item_ids: itemIds },
      key.current,
    );
    setPlaced(true); // keeps the page from flashing "cart is empty" while it navigates
    setVoucher(null);
    void useCart.getState().load();
    router.replace(`/order/success/${encodeURIComponent(order.order_number)}`); // replace: Back must not return to the filled checkout
  };

  const submit = handleSubmit(async (v) => {
    setPlacing(true);
    try {
      await place(v);
    } catch (error) {
      const fresh = error instanceof ApiError ? (error.details.quote as QuoteOut | undefined) : undefined;
      if (fresh) replace(fresh);
      push((error as Error).message, "error");
    } finally {
      setPlacing(false);
      inFlight.current = false;
    }
  }, () => {
    inFlight.current = false;
  });
  // The ref blocks a second click before React has had time to disable the button.
  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (inFlight.current) return;
    inFlight.current = true;
    void submit(e);
  };

  if (!mounted || !ready || placed) {
    return <div className="grid gap-6 lg:grid-cols-[1fr_23.75rem]"><Skeleton className="h-96" /><Skeleton className="h-72" /></div>;
  }
  if (lines.length === 0) {
    return (
      <EmptyState title="Your cart is empty" body="Add something you like. You pay the rider in cash when it arrives." action={<ButtonLink href="/">Start shopping</ButtonLink>} />
    );
  }

  const total = quote ? taka(quote.total_poisha) : subtotal;
  const message = voucherMsg ?? (quote?.coupon ? { ok: quote.coupon.applied, text: quote.coupon.message } : null);
  const summary = (
    <div className="space-y-4 rounded-card border border-line bg-surface p-5">
      <h2 className="text-[1.25rem]">Order summary</h2>
      <DeliveryAreaSelect value={zone} onChange={pickZone} />
      <div className="flex gap-2">
        <div className="min-w-0 flex-1"><TextInput icon={Ticket} value={voucherInput} onChange={(e) => setVoucherInput(e.target.value)} placeholder="Voucher code" aria-label="Voucher code" /></div>
        <Button type="button" variant="outline" onClick={onApply} loading={checking} className="min-w-[5.25rem]">Apply</Button>
      </div>
      {message && <p role="status" className={`flex items-center gap-1.5 text-[0.8125rem] font-medium ${message.ok ? "text-success" : "text-danger"}`}>{message.ok ? <Check size="0.875rem" weight="bold" aria-hidden="true" /> : <WarningCircle size="0.875rem" weight="bold" aria-hidden="true" />}{message.text}</p>}
      <dl className="space-y-2 text-sm">
        <div className="flex justify-between"><dt className="text-muted">Items ({itemCount})</dt><dd><Money amount={subtotal} /></dd></div>
        <div className="flex justify-between"><dt className="text-muted">Delivery · {zoneName(zone)}</dt><dd>{quote ? <Money amount={taka(quote.delivery_fee_poisha)} /> : "…"}</dd></div>
        {quote && quote.discount_poisha > 0 && <div className="flex justify-between text-success"><dt>Voucher {quote.coupon?.code}</dt><dd>−<Money amount={taka(quote.discount_poisha)} /></dd></div>}
      </dl>
      <div className="border-t border-line pt-4">
        <div className="eyebrow text-muted">Pay on delivery</div>
        <AnimatedMoney amount={total} className="text-[2.125rem] font-extrabold" />
      </div>
      {quoteError && <p role="alert" className="text-[0.8125rem] font-medium text-danger">{quoteError}</p>}
      <Button type="submit" form="checkout-form" size="lg" className="hidden w-full lg:inline-flex" disabled={placing || !quote || blocking.length > 0} aria-busy={placing}>{placing ? <><LogoLoader size="sm" tone="current" />Placing order…</> : "Place order"}</Button>
      <p className="text-[0.8125rem] text-muted">We confirm cash-on-delivery orders with an SMS code or a call before they ship.</p>
      <ul className="space-y-3 rounded-card bg-page p-4 text-[0.8125rem]">
        <li className="flex items-center gap-3"><FeatureIcon icon={SealCheck} size="1.375rem" className="size-9 rounded-lg" /> {parcels.length > 1 ? "All sellers are" : "The seller is"} KYC-verified</li>
        <li className="flex items-center gap-3"><FeatureIcon icon={ArrowCounterClockwise} size="1.375rem" className="size-9 rounded-lg" /> Refunds paid within 10 days of an approved return</li>
      </ul>
    </div>
  );

  return (
    <form id="checkout-form" onSubmit={onSubmit} noValidate className="grid items-start gap-6 pb-24 lg:grid-cols-[1fr_23.75rem] lg:pb-0">
      <div className="space-y-6">
        {(blocking.length > 0 || priceNotes.length > 0) && (
          <section id="checkout-problems" role="alert" className="space-y-3 rounded-card border border-danger/30 bg-danger-soft p-5">
            <h2 className="text-[1.25rem]">{blocking.length ? "Please fix these first" : "Prices changed"}</h2>
            <ul className="space-y-2 text-sm">
              {[...blocking, ...priceNotes].map((p, i) => {
                const line = lines.find((l) => l.item.line!.itemId === p.item_id);
                return (
                  <li key={`${p.code}-${p.item_id}-${i}`} className="flex flex-wrap items-center justify-between gap-2">
                    <span>{p.message}</span>
                    {p.blocking && line && <Button type="button" variant="outline" size="sm" onClick={() => void removeLine(lineKey(line.item))}>Remove item</Button>}
                  </li>
                );
              })}
            </ul>
            {blocking.some((p) => p.code === "needs_prescription") && <p className="text-[0.8125rem] text-muted">Online prescription approval is not available yet, so prescription medicine cannot be ordered here for now.</p>}
          </section>
        )}

        <section className="rounded-card border border-line bg-surface p-5">
          <h2 className="text-[1.25rem]">Your cart · {itemCount} item{itemCount > 1 ? "s" : ""}</h2>
          <p className="mb-4 text-sm text-muted">Ships as {parcels.length} parcel{parcels.length > 1 ? "s" : ""}</p>
          <ParcelList parcels={parcels} sellers={sellers} district={zone} />
        </section>

        <section className="rounded-card border border-line bg-surface p-5">
          <h2 className="mb-4 text-[1.25rem]">Delivery address</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <TextInput label="Full name" required icon={User} autoComplete="name" placeholder="e.g. Rafiq Hasan" error={errors.name?.message} valid={!errors.name && Boolean(watch("name"))} {...register("name")} />
            <PhoneInput
              label="Mobile number"
              required
              value={watch("phone")}
              onChange={(d) => setValue("phone", normalizeBdPhone(d), { shouldValidate: Boolean(errors.phone), shouldDirty: true })}
              onBlur={() => void trigger("phone")}
              error={errors.phone?.message}
              valid={!errors.phone && watch("phone").length === 11}
            />
            <Field label="District" error={errors.district?.message}>
              <DistrictCombobox
                districts={districts}
                value={districtName}
                onValueChange={(v) => {
                  setValue("district", v, { shouldValidate: true });
                  setValue("area", districts.find((d) => d.name === v)?.areas[0] ?? "", { shouldValidate: true });
                }}
              />
            </Field>
            <Field label="Area / thana" error={errors.area?.message}>
              <AreaCombobox areas={areas} value={area} onValueChange={(v) => setValue("area", v, { shouldValidate: true })} disabled={!districtName} />
            </Field>
            <div className="sm:col-span-2"><TextArea label="House, road and landmark" required icon={House} maxLength={255} autoComplete="street-address" placeholder="House, road, landmark" error={errors.address?.message} {...register("address")} /></div>
          </div>
        </section>

        <section className="rounded-card border border-line bg-surface p-5">
          <h2 className="mb-4 text-[1.25rem]">Payment</h2>
          <div role="radiogroup" aria-label="Payment method" className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2"><RadioCard selected title="Cash on delivery" description="Pay each rider when your parcel arrives. No advance payment." /></div>
            {["bKash", "Nagad", "Card"].map((m) => <RadioCard key={m} disabled title={m} badge="Coming later" />)}
          </div>
        </section>
      </div>

      <div className="order-summary-still lg:sticky lg:top-4">{summary}</div>

      {/* Mobile sticky bar */}
      <div className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-between gap-3 border-t border-line bg-surface p-3 shadow-float lg:hidden">
        <div><div className="text-[0.6875rem] text-muted">Pay on delivery</div><Money amount={total} className="text-xl font-extrabold" /></div>
        <Button type="submit" size="lg" disabled={placing || !quote || blocking.length > 0} aria-busy={placing} className="min-w-[8.125rem] gap-2">{placing ? <><LogoLoader size="sm" tone="current" />Placing order…</> : "Place order"}</Button>
      </div>
    </form>
  );
}
