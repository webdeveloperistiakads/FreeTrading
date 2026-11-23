"use client";

import { useEffect, useMemo, useState } from "react";
import { useTransitionRouter } from "@/lib/view-transitions";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { applyVoucher, getDistricts, getSellers, placeOrder } from "@/lib/api";
import { BD_PHONE, splitParcels, totals } from "@/lib/pricing";
import { useCart, useLocation } from "@/lib/stores";
import { useCartLines } from "@/lib/use-cart-lines";
import { Money } from "@/components/ui/money";
import { Button, ButtonLink } from "@/components/ui/button";
import { EmptyState, RadioCard, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlays";
import { FeatureIcon, SealCheck, ArrowCounterClockwise, Check, WarningCircle } from "@/components/ui/icons";
import { ParcelList } from "@/components/checkout/parcel-list";
import type { District, Seller, Voucher } from "@/types";

const schema = z.object({
  name: z.string().trim().min(2, "Enter your full name"),
  phone: z.string().regex(BD_PHONE, "Enter a valid mobile number, like 01712345678"),
  district: z.string().min(1, "Choose a district"),
  area: z.string().min(1, "Choose an area"),
  address: z.string().trim().min(5, "Enter your house, road and landmark"),
});
type FormValues = z.infer<typeof schema>;

const input = "w-full rounded-control border bg-surface px-3 py-2.5 text-sm";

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

  const { register, handleSubmit, watch, setValue, formState: { errors } } = useForm<FormValues>({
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
  const areas = districts.find((d) => d.name === district)?.areas ?? [];
  const parcels = useMemo(() => splitParcels(lines, district || "Dhaka"), [lines, district]);
  const sum = totals(parcels, voucher);
  const itemCount = lines.reduce((n, l) => n + l.item.qty, 0);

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
    setPlacing(true);
    const orders = await placeOrder({ ...v, lines: lines.map((l) => l.item), voucherCode: voucher?.code });
    removeMany(lines.map((l) => l.item.productId));
    setCartVoucher(null);
    router.push(`/order/success?o=${orders.map((o) => o.id).join(",")}`);
  });

  if (!mounted || !ready) {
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
      <div className="flex gap-2">
        <input value={voucherInput} onChange={(e) => setVoucherInput(e.target.value)} placeholder="Voucher code" aria-label="Voucher code" className={`${input} border-line`} />
        <Button type="button" variant="outline" onClick={onApply} loading={checking} className="min-w-[84px]">Apply</Button>
      </div>
      {voucherMsg && <p role="status" className={`flex items-center gap-1.5 text-[13px] font-medium ${voucherMsg.ok ? "text-success" : "text-danger"}`}>{voucherMsg.ok ? <Check size={14} weight="bold" aria-hidden="true" /> : <WarningCircle size={14} weight="bold" aria-hidden="true" />}{voucherMsg.text}</p>}
      <dl className="space-y-2 text-sm">
        <div className="flex justify-between"><dt className="text-muted">Items ({itemCount})</dt><dd><Money amount={sum.items} /></dd></div>
        <div className="flex justify-between"><dt className="text-muted">Delivery · {sum.parcels} parcel{sum.parcels > 1 ? "s" : ""} × <Money amount={parcels[0]?.delivery ?? 0} /></dt><dd><Money amount={sum.delivery} /></dd></div>
        {sum.discount > 0 && <div className="flex justify-between text-success"><dt>Voucher {voucher?.code}</dt><dd>−<Money amount={sum.discount} /></dd></div>}
      </dl>
      <div className="border-t border-line pt-4">
        <div className="eyebrow text-muted">Pay on delivery</div>
        <Money amount={sum.total} className="text-[34px] font-extrabold" />
      </div>
      <Button type="submit" form="checkout-form" size="lg" className="hidden w-full lg:inline-flex" loading={placing}>Place order</Button>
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
          <ParcelList parcels={parcels} sellers={sellers} district={district || "Dhaka"} />
        </section>

        <section className="rounded-card border border-line bg-surface p-5">
          <h2 className="mb-4 text-[20px]">Delivery address</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name" error={errors.name?.message}><input {...register("name")} autoComplete="name" className={`${input} ${errors.name ? "border-danger" : "border-line"}`} placeholder="e.g. Rafiq Hasan" /></Field>
            <Field label="Mobile number" error={errors.phone?.message}><input {...register("phone")} inputMode="tel" autoComplete="tel" className={`${input} ${errors.phone ? "border-danger" : "border-line"}`} placeholder="01XXXXXXXXX" /></Field>
            <Field label="District" error={errors.district?.message}>
              <select {...register("district", { onChange: (e) => setValue("area", districts.find((d) => d.name === e.target.value)?.areas[0] ?? "") })} className={`${input} border-line`}>
                {districts.map((d) => <option key={d.name}>{d.name}</option>)}
              </select>
            </Field>
            <Field label="Area / thana" error={errors.area?.message}>
              <select {...register("area")} className={`${input} ${errors.area ? "border-danger" : "border-line"}`}>
                <option value="">Choose an area</option>
                {areas.map((a) => <option key={a}>{a}</option>)}
              </select>
            </Field>
            <div className="sm:col-span-2"><Field label="House, road and landmark" error={errors.address?.message}><textarea {...register("address")} rows={2} autoComplete="street-address" className={`${input} ${errors.address ? "border-danger" : "border-line"}`} placeholder="House, road, landmark" /></Field></div>
          </div>
        </section>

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
        <Button type="submit" size="lg" loading={placing} className="min-w-[130px]">Place order</Button>
      </div>
    </form>
  );
}
