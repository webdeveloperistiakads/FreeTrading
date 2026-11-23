"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useTransitionRouter } from "@/lib/view-transitions";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { applyVoucher, getDistricts, getSellers } from "@/lib/api";
import { placeOrderWithInvoice } from "@/store/orders";
import { BD_PHONE, splitParcels, totals, zoneFee, zoneName, zoneOfDistrict } from "@/lib/pricing";
import { useCart, useDeliveryZone, useLocation } from "@/lib/stores";
import { useCartLines } from "@/lib/use-cart-lines";
import { Money } from "@/components/ui/money";
import { LogoLoader } from "@/components/ui/logo-loader";
import { AreaCombobox, DistrictCombobox } from "@/components/ui/location-fields";
import { PrescriptionUpload } from "@/components/pharmacy/PrescriptionUpload";
import { AnimatedMoney } from "@/components/ui/animated-money";
import { DeliveryAreaSelect } from "@/components/checkout/DeliveryAreaSelect";
import { Button, ButtonLink } from "@/components/ui/button";
import { EmptyState, RadioCard, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlays";
import { FeatureIcon, SealCheck, ArrowCounterClockwise, Check, WarningCircle } from "@/components/ui/icons";
import { ParcelList } from "@/components/checkout/parcel-list";
import type { District, Seller, Voucher } from "@/types";

const schema = z.object({
  name: z.string().trim().min(2, "Enter your full name"),
  phone: z.string().regex(BD_PHONE, "Enter a valid Bangladesh mobile number, like 1712345678"),
  district: z.string().min(1, "Choose a district"),
  area: z.string().min(1, "Choose an area"),
  address: z.string().trim().min(5, "Enter your house, road and landmark"),
});
type FormValues = z.infer<typeof schema>;

const input = "w-full rounded-control border bg-surface px-3 py-2.5 text-sm";

/** Any typed, pasted or autofilled form (+8801712345678, 8801712345678, 01712345678, 1712345678) becomes 01712345678. */
export function normalizeBdPhone(raw: string): string {
  let d = raw.replace(/\D/g, "");
  if (d.startsWith("880")) d = d.slice(3);
  if (d.startsWith("0")) d = d.slice(1);
  d = d.slice(0, 10);
  return d ? "0" + d : "";
}

function Field({ label, error, children }: { label: string; error?: string; children: React.ReactNode }) {
  return (
    <label className="block text-sm font-medium">
      {label}
      <div className="mt-1">{children}</div>
      {error && <span role="alert" className="mt-1 block text-xs font-normal text-danger">{error}</span>}
    </label>
  );
}

export function CheckoutView() {
  const router = useTransitionRouter();
  const { lines: allLines, ready } = useCartLines();
  const unselected = useCart((s) => s.unselected);
  const cartVoucher = useCart((s) => s.voucher);
  const removeMany = useCart((s) => s.removeMany);
  const setCartVoucher = useCart((s) => s.setVoucher);
  // Only the items ticked in the cart are checked out.
  const lines = useMemo(() => allLines.filter((l) => !unselected.includes(l.item.productId)), [allLines, unselected]);
  const loc = useLocation();
  const push = useToast((s) => s.push);
  const [districts, setDistricts] = useState<District[]>([]);
  const [sellers, setSellers] = useState<Seller[]>([]);
  const [mounted, setMounted] = useState(false);
  const [voucherInput, setVoucherInput] = useState("");
  const [voucher, setVoucher] = useState<Voucher | undefined>();
  const [voucherMsg, setVoucherMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [checking, setChecking] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [placed, setPlaced] = useState(false);
  const [rxFile, setRxFile] = useState<File | null>(null);

  const { register, handleSubmit, watch, setValue, trigger, formState: { errors } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", phone: "", district: "Dhaka", area: "", address: "" },
  });

  useEffect(() => {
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

  // A voucher applied in the cart carries over.
  useEffect(() => {
    if (!ready || !cartVoucher || voucher) return;
    void applyVoucher(cartVoucher, lines.reduce((n, l) => n + l.product.price * l.item.qty, 0)).then((res) => {
      if (res.ok) setVoucher(res.voucher);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, cartVoucher]);

  const district = watch("district");
  const [zone, setZone] = useDeliveryZone();
  // Choosing another district updates the delivery area (the shopper can still override it in the picker). The first value is left alone.
  const lastDistrict = useRef<string | null>(null);
  useEffect(() => {
    if (!district) return;
    if (lastDistrict.current !== null && lastDistrict.current !== district) setZone(zoneOfDistrict(district));
    lastDistrict.current = district;
  }, [district, setZone]);
  const areas = districts.find((d) => d.name === district)?.areas ?? [];
  const parcels = useMemo(() => splitParcels(lines, zone), [lines, zone]);
  const sum = totals(parcels, voucher);
  const itemCount = lines.reduce((n, l) => n + l.item.qty, 0);
  const rxLines = lines.filter((l) => l.product.rx);
  const needsRx = rxLines.length > 0;

  const onApply = async () => {
    if (!voucherInput.trim()) return;
    setChecking(true);
    const res = await applyVoucher(voucherInput, sum.items);
    setChecking(false);
    if (res.ok) {
      setVoucher(res.voucher);
      setVoucherMsg({ ok: true, text: res.message });
      push(res.message);
    } else {
      setVoucher(undefined);
      setVoucherMsg({ ok: false, text: res.message });
      push(res.message, "error");
    }
  };

  const onSubmit = handleSubmit(async (v) => {
    if (needsRx && !rxFile) {
      push("Please upload your prescription before placing the order", "error");
      document.getElementById("rx-required")?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    setPlacing(true);
    // 800ms minimum so the "Placing order…" state is seen; the order and its invoice are created in the mock store
    const [{ orders }] = await Promise.all([
      placeOrderWithInvoice({ ...v, zone, lines: lines.map((l) => l.item), voucherCode: voucher?.code }, { prescription: needsRx && Boolean(rxFile) }),
      new Promise((r) => setTimeout(r, 800)),
    ]);
    setPlaced(true); // keeps the page from flashing "cart is empty" while it navigates
    removeMany(lines.map((l) => l.item.productId));
    setCartVoucher(null);
    router.replace(`/order/success/${encodeURIComponent(orders[0]!.id)}`); // replace: Back must not return to the filled checkout
  });

  if (!mounted || !ready || placed) {
    return <div className="grid gap-6 lg:grid-cols-[1fr_380px]"><Skeleton className="h-96" /><Skeleton className="h-72" /></div>;
  }
  if (lines.length === 0) {
    return (
      <EmptyState title="Your cart is empty" body="Add something you like. You pay the rider in cash when it arrives." action={<ButtonLink href="/">Start shopping</ButtonLink>} />
    );
  }

  const summary = (
    <div className="space-y-4 rounded-card border border-line bg-surface p-5">
      <h2 className="text-[20px]">Order summary</h2>
      <DeliveryAreaSelect />
      <div className="flex gap-2">
        <input value={voucherInput} onChange={(e) => setVoucherInput(e.target.value)} placeholder="Voucher code" aria-label="Voucher code" className={`${input} border-line`} />
        <Button type="button" variant="outline" onClick={onApply} loading={checking} className="min-w-[84px]">Apply</Button>
      </div>
      {voucherMsg && <p role="status" className={`flex items-center gap-1.5 text-[13px] font-medium ${voucherMsg.ok ? "text-success" : "text-danger"}`}>{voucherMsg.ok ? <Check size={14} weight="bold" aria-hidden="true" /> : <WarningCircle size={14} weight="bold" aria-hidden="true" />}{voucherMsg.text}</p>}
      <dl className="space-y-2 text-sm">
        <div className="flex justify-between"><dt className="text-muted">Items ({itemCount})</dt><dd><Money amount={sum.items} /></dd></div>
        <div className="flex justify-between"><dt className="text-muted">Delivery · {zoneName(zone)}{sum.parcels > 1 && <> · {sum.parcels} parcels × <Money amount={zoneFee(zone)} /></>}</dt><dd><Money amount={sum.delivery} /></dd></div>
        {needsRx && <div className="flex justify-between"><dt className="text-muted">Prescription</dt><dd className={rxFile ? "font-semibold text-success" : "font-semibold text-danger"}>{rxFile ? "Uploaded" : "Required"}</dd></div>}
        {sum.discount > 0 && <div className="flex justify-between text-success"><dt>Voucher {voucher?.code}</dt><dd>−<Money amount={sum.discount} /></dd></div>}
      </dl>
      <div className="border-t border-line pt-4">
        <div className="eyebrow text-muted">Pay on delivery</div>
        <AnimatedMoney amount={sum.total} className="text-[34px] font-extrabold" />
      </div>
      <Button type="submit" form="checkout-form" size="lg" className="hidden w-full lg:inline-flex" disabled={placing} aria-busy={placing}>{placing ? <><LogoLoader size="sm" tone="current" />Placing order…</> : "Place order"}</Button>
      <p className="text-[13px] text-muted">We confirm cash-on-delivery orders with an SMS code or a call before they ship.</p>
      <ul className="space-y-3 rounded-card bg-page p-4 text-[13px]">
        <li className="flex items-center gap-3"><FeatureIcon icon={SealCheck} size={22} className="size-9 rounded-lg" /> {parcels.length > 1 ? "All sellers are" : "The seller is"} KYC-verified</li>
        <li className="flex items-center gap-3"><FeatureIcon icon={ArrowCounterClockwise} size={22} className="size-9 rounded-lg" /> Refunds paid within 10 days of an approved return</li>
      </ul>
    </div>
  );

  return (
    <form id="checkout-form" onSubmit={onSubmit} noValidate className="grid items-start gap-6 pb-24 lg:grid-cols-[1fr_380px] lg:pb-0">
      <div className="space-y-6">
        <section className="rounded-card border border-line bg-surface p-5">
          <h2 className="text-[20px]">Your cart · {itemCount} item{itemCount > 1 ? "s" : ""}</h2>
          <p className="mb-4 text-sm text-muted">Ships as {parcels.length} parcel{parcels.length > 1 ? "s" : ""}</p>
          <ParcelList parcels={parcels} sellers={sellers} district={zone} />
        </section>

        <section className="rounded-card border border-line bg-surface p-5">
          <h2 className="mb-4 text-[20px]">Delivery address</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name" error={errors.name?.message}><input {...register("name")} autoComplete="name" className={`${input} ${errors.name ? "border-danger" : "border-line"}`} placeholder="e.g. Rafiq Hasan" /></Field>
            <Field label="Mobile number" error={errors.phone?.message}>
              <div className={`flex overflow-hidden rounded-control border bg-surface focus-within:border-brand focus-within:ring-4 focus-within:ring-brand/15 ${errors.phone ? "border-danger" : "border-line"}`}>
                <span className="flex shrink-0 items-center border-r border-line bg-page px-3 text-sm font-semibold" aria-label="Bangladesh country code 880">+880</span>
                <input
                  value={watch("phone").slice(1)}
                  onChange={(e) => {
                    const v = normalizeBdPhone(e.target.value);
                    e.target.value = v.slice(1); // also fixes the DOM when the cleaned value equals the old state (e.g. a lone "+")
                    setValue("phone", v, { shouldValidate: Boolean(errors.phone), shouldDirty: true });
                  }}
                  onBlur={() => void trigger("phone")}
                  inputMode="numeric"
                  autoComplete="tel-national"
                  maxLength={16}
                  placeholder="1XXXXXXXXX"
                  className="w-full min-w-0 bg-transparent px-3 py-2.5 text-sm outline-none"
                />
              </div>
            </Field>
            <Field label="District" error={errors.district?.message}>
              <DistrictCombobox
                districts={districts}
                value={district}
                onValueChange={(v) => {
                  setValue("district", v, { shouldValidate: true });
                  setValue("area", districts.find((d) => d.name === v)?.areas[0] ?? "", { shouldValidate: true });
                }}
              />
            </Field>
            <Field label="Area / thana" error={errors.area?.message}>
              <AreaCombobox areas={areas} value={watch("area")} onValueChange={(v) => setValue("area", v, { shouldValidate: true })} disabled={!district} />
            </Field>
            <div className="sm:col-span-2"><Field label="House, road and landmark" error={errors.address?.message}><textarea {...register("address")} rows={2} autoComplete="street-address" className={`${input} ${errors.address ? "border-danger" : "border-line"}`} placeholder="House, road, landmark" /></Field></div>
          </div>
        </section>

        {needsRx && (
          <section id="rx-required" className="rounded-card border border-line bg-surface p-5" aria-labelledby="rx-title">
            <h2 id="rx-title" className="text-[20px]">Prescription needed</h2>
            <p className="mb-4 mt-1 text-sm text-muted">{rxLines.map((l) => l.product.title.split(" (")[0]).join(", ")} {rxLines.length > 1 ? "need" : "needs"} a valid prescription. A pharmacist verifies it before your order ships. Required before you can place the order.</p>
            <PrescriptionUpload mode="attach" onChange={setRxFile} />
          </section>
        )}

        <section className="rounded-card border border-line bg-surface p-5">
          <h2 className="mb-4 text-[20px]">Payment</h2>
          <div role="radiogroup" aria-label="Payment method" className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2"><RadioCard selected title="Cash on delivery" description="Pay each rider when your parcel arrives. No advance payment." /></div>
            {["bKash", "Nagad", "Card"].map((m) => <RadioCard key={m} disabled title={m} badge="Coming later" />)}
          </div>
        </section>
      </div>

      <div className="order-summary-still lg:sticky lg:top-4">{summary}</div>

      {/* Mobile sticky bar */}
      <div className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-between gap-3 border-t border-line bg-surface p-3 shadow-float lg:hidden">
        <div><div className="text-[11px] text-muted">Pay on delivery</div><Money amount={sum.total} className="text-xl font-extrabold" /></div>
        <Button type="submit" size="lg" disabled={placing} aria-busy={placing} className="min-w-[130px] gap-2">{placing ? <><LogoLoader size="sm" tone="current" />Placing order…</> : "Place order"}</Button>
      </div>
    </form>
  );
}
