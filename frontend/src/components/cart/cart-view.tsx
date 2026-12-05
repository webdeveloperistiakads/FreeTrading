"use client";

import { TextInput } from "@/components/forms";
import { Ticket } from "@phosphor-icons/react";
import { useEffect, useMemo, useState } from "react";
import { Link, useTransitionRouter } from "@/lib/view-transitions";
import { getCartRecommendations, getProductsByIds, getSellers } from "@/lib/api";
import { quoteCheckout, type QuoteIn } from "@/lib/api/cart";
import { FREE_DELIVERY_AT } from "@/config/site";
import { etaRange, splitParcels, totals, zoneName } from "@/lib/pricing";
import { lineKey, useCart, useDeliveryZone, useLocation } from "@/lib/stores";
import { useCartLines } from "@/lib/use-cart-lines";
import { useQuote } from "@/lib/use-quote";
import { CartAnimation } from "@/components/cart/CartAnimation";
import { CartRow, FreeDeliveryBar, RecCard, SavedRow } from "@/components/cart/cart-parts";
import { LocationPicker } from "@/components/ui/location-picker";
import { Money } from "@/components/ui/money";
import { AnimatedMoney } from "@/components/ui/animated-money";
import { DeliveryAreaSelect } from "@/components/checkout/DeliveryAreaSelect";
import { Breadcrumb, useToast } from "@/components/ui/overlays";
import { LiquidButton } from "@/components/ui/LiquidButton";
import { ButtonLink } from "@/components/ui/button";
import { FeatureIcon, ArrowCounterClockwise, Check, MapPin, Money as MoneyIcon, Receipt, SealCheck, WarningCircle } from "@/components/ui/icons";
import type { Product, Seller } from "@/types";

const SEEN = "ft-cart-seen";
const rise = (i: number) => ({ "--i": i }) as React.CSSProperties;

export function CartView() {
  const router = useTransitionRouter();
  const push = useToast((s) => s.push);
  const { lines, ready: linesReady } = useCartLines();
  const items = useCart((s) => s.items);
  const saved = useCart((s) => s.saved);
  const unselected = useCart((s) => s.unselected);
  const voucherCode = useCart((s) => s.voucher);
  const status = useCart((s) => s.status);
  const { setAllSelected, moveToCart, removeSaved, setVoucher } = useCart.getState();
  const loc = useLocation();

  const [mounted, setMounted] = useState(false);
  const [intro, setIntro] = useState<"pending" | "full" | "short" | "done">("pending");
  const [sellers, setSellers] = useState<Seller[]>([]);
  const [savedProducts, setSavedProducts] = useState<Product[]>([]);
  const [recs, setRecs] = useState<Product[]>([]);
  const [place, setPlace] = useState(false);
  const [exiting, setExiting] = useState(false);
  const [input, setInput] = useState("");
  const [checking, setChecking] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    setMounted(true);
    void getSellers().then(setSellers);
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setIntro("done"); // reduced motion: no animation, the page just fades in
      return;
    }
    let seen = false;
    try {
      seen = Boolean(sessionStorage.getItem(SEEN));
      sessionStorage.setItem(SEEN, "1");
    } catch {}
    setIntro(seen ? "short" : "full");
  }, []);

  // Click anywhere or Esc skips the intro at once.
  useEffect(() => {
    if (intro !== "full" && intro !== "short") return;
    const skip = () => setIntro("done");
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && skip();
    window.addEventListener("pointerdown", skip);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("pointerdown", skip);
      window.removeEventListener("keydown", onKey);
    };
  }, [intro]);

  const savedKey = [...new Set(saved.map((s) => s.productId))].join(",");
  useEffect(() => {
    void getProductsByIds(savedKey ? savedKey.split(",") : []).then(setSavedProducts);
  }, [savedKey]);
  const cartKey = items.map((i) => i.productId).join(",");
  useEffect(() => {
    void getCartRecommendations(cartKey ? cartKey.split(",") : []).then(setRecs);
  }, [cartKey]);

  const [zone] = useDeliveryZone();
  const selectedLines = useMemo(() => lines.filter((l) => !unselected.includes(lineKey(l.item))), [lines, unselected]);
  const parcelsAll = useMemo(() => splitParcels(lines, zone), [lines, zone]);
  const parcelsSel = useMemo(() => splitParcels(selectedLines, zone), [selectedLines, zone]);
  // The server prices the ticked items (voucher and delivery fee included).
  const request: QuoteIn | null = mounted && selectedLines.length
    ? {
        address: { area: "", delivery_zone: zone === "inside" ? "inside_dhaka" : "outside_dhaka" },
        coupon_code: voucherCode,
        item_ids: selectedLines.map((l) => l.item.line!.itemId),
      }
    : null;
  const { quote } = useQuote(request, selectedLines.map((l) => `${l.item.line!.itemId}:${l.item.qty}`).join(","));
  const local = totals(parcelsSel);
  const sum = quote
    ? { items: quote.subtotal_poisha / 100, delivery: quote.delivery_fee_poisha / 100, discount: quote.discount_poisha / 100, total: quote.total_poisha / 100 }
    : local;
  const selectedQty = selectedLines.reduce((n, l) => n + l.item.qty, 0);
  const totalQty = items.reduce((n, i) => n + i.qty, 0);
  const allSelected = lines.length > 0 && selectedLines.length === lines.length;
  const dataReady = mounted && linesReady && sellers.length > 0;
  const eta = mounted ? etaRange(zone) : "";

  const onApply = async () => {
    const code = input.trim();
    if (!code) return;
    if (!request) {
      setMsg({ ok: false, text: "Select at least one item first." });
      return;
    }
    setChecking(true);
    try {
      const coupon = (await quoteCheckout({ ...request, coupon_code: code })).coupon;
      setVoucher(coupon?.applied ? coupon.code : null);
      setMsg({ ok: Boolean(coupon?.applied), text: coupon?.message ?? "That voucher code is not valid." });
    } catch (error) {
      setMsg({ ok: false, text: (error as Error).message });
    }
    setChecking(false);
  };
  const proceed = () => {
    if (selectedLines.length === 0) {
      push("Select at least one item to check out", "error");
      return;
    }
    setExiting(true);
  };

  const summary = (
    <div className="space-y-4 rounded-card border border-line bg-surface p-5">
      <FreeDeliveryBar amount={sum.items} />
      <div className={FREE_DELIVERY_AT === null ? undefined : "border-t border-line pt-4"}>
        <h2 className="mb-3 text-[1.25rem]">Order summary</h2>
        <DeliveryAreaSelect />
        <div className="flex gap-2">
          <div className="min-w-0 flex-1"><TextInput icon={Ticket} value={input} onChange={(e) => setInput(e.target.value)} placeholder="Voucher code" aria-label="Voucher code" /></div>
          <LiquidButton type="button" variant="outline-light" onClick={onApply} loading={checking} className="min-w-[5.25rem]">Apply</LiquidButton>
        </div>
        {msg && (
          <p role="status" className={`mt-2 flex items-center gap-1.5 text-[0.8125rem] font-medium ${msg.ok ? "text-success" : "text-danger"}`}>
            {msg.ok ? <Check size="0.875rem" weight="bold" aria-hidden="true" /> : <WarningCircle size="0.875rem" weight="bold" aria-hidden="true" />}
            {msg.text}
          </p>
        )}
        {quote?.coupon && !msg && <p className={`mt-2 text-[0.8125rem] font-medium ${quote.coupon.applied ? "text-success" : "text-danger"}`}>{quote.coupon.applied ? `Voucher ${quote.coupon.code} applied` : quote.coupon.message}</p>}
      </div>
      <dl className="space-y-2 text-sm">
        <div className="flex justify-between"><dt className="text-muted">Items ({selectedQty})</dt><dd><Money amount={sum.items} /></dd></div>
        <div className="flex justify-between"><dt className="text-muted">Delivery · {zoneName(zone)}</dt><dd><Money amount={sum.delivery} /></dd></div>
        {sum.discount > 0 && (
          <div className="flex justify-between text-success"><dt>Voucher {quote?.coupon?.code}</dt><dd>−<Money amount={sum.discount} /></dd></div>
        )}
      </dl>
      <div className="border-t border-line pt-4">
        <div className="eyebrow text-muted">Pay on delivery</div>
        <AnimatedMoney amount={sum.total} className="text-[2.125rem] font-extrabold" />
      </div>
      <LiquidButton type="button" variant="primary" size="lg" className="w-full" onClick={proceed}>Proceed to checkout</LiquidButton>
      <p className="text-[0.8125rem] text-muted">No advance payment. Pay the rider when your parcel arrives.</p>
    </div>
  );

  const trust = (
    <ul className="space-y-3 rounded-card border border-line bg-surface p-5 text-[0.8125rem]">
      <li className="flex items-center gap-3"><FeatureIcon icon={SealCheck} size="1.375rem" className="size-9 rounded-lg" />Verified sellers</li>
      <li className="flex items-center gap-3"><FeatureIcon icon={MoneyIcon} size="1.375rem" className="size-9 rounded-lg" />Cash on delivery</li>
      <li className="flex items-center gap-3"><FeatureIcon icon={Receipt} size="1.375rem" className="size-9 rounded-lg" />Return window shown on every product</li>
      <li className="flex items-center gap-3"><FeatureIcon icon={ArrowCounterClockwise} size="1.375rem" className="size-9 rounded-lg" />Refunds within 10 days</li>
    </ul>
  );

  const recsRow = recs.length > 0 && (
    <section aria-labelledby="rec" className="cart-rise space-y-3 overflow-x-clip" style={rise(4)}>
      <h2 id="rec" className="text-[1.5rem]">You may also like</h2>
      <ul className="no-scrollbar flex snap-x gap-3 overflow-x-auto pb-2">{recs.map((p) => <RecCard key={p.id} product={p} />)}</ul>
    </section>
  );

  const savedSection = saved.length > 0 && savedProducts.length > 0 && (
    <section aria-labelledby="saved" className="cart-rise space-y-3" style={rise(3)}>
      <h2 id="saved" className="text-[1.5rem]">Saved for later ({saved.length})</h2>
      <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
        {saved.map((entry) => {
          const p = savedProducts.find((x) => x.id === entry.productId);
          const key = lineKey(entry);
          return p ? <SavedRow key={key} product={p} onMove={() => void moveToCart(key)} onRemove={() => removeSaved(key)} /> : null;
        })}
      </ul>
    </section>
  );

  let body: React.ReactNode;
  if (intro === "pending") {
    body = <div className="min-h-[22.5rem]" />;
  } else if (intro === "full" || intro === "short") {
    body = (
      <div className="grid min-h-[22.5rem] place-items-center">
        <CartAnimation mode={intro} ready={dataReady} onDone={() => setIntro("done")} />
      </div>
    );
  } else if (status === "error" && items.length === 0) {
    body = (
      <div className="flex flex-col items-center rounded-card border border-dashed border-line bg-surface px-6 py-10 text-center">
        <h2 className="text-[1.625rem]">We could not load your cart</h2>
        <p className="mt-1 text-muted">Check your connection and try again. Your items are safe.</p>
        <LiquidButton type="button" variant="primary" size="lg" className="mt-5" onClick={() => void useCart.getState().load()}>Try again</LiquidButton>
      </div>
    );
  } else if (items.length === 0 && status !== "ready") {
    body = <div className="min-h-[22.5rem]" />;
  } else if (items.length === 0) {
    body = (
      <div className="space-y-10">
        <div className="cart-rise flex flex-col items-center rounded-card border border-dashed border-line bg-surface px-6 py-10 text-center">
          <CartAnimation mode="idle" label={false} />
          <h2 className="mt-2 text-[1.625rem]">Your cart is empty</h2>
          <p className="mt-1 text-muted">Find something you love</p>
          <ButtonLink href="/" size="lg" className="mt-5">Start shopping</ButtonLink>
        </div>
        {savedSection}
        {recsRow}
      </div>
    );
  } else {
    body = (
      <div className="space-y-10">
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_23.75rem]">
          <div className="space-y-4">
            <div className="cart-rise flex flex-wrap items-center justify-between gap-2 rounded-card border border-line bg-surface px-4 py-3 text-sm" style={rise(0)}>
              <span className="flex items-center gap-2 font-semibold"><MapPin size="1.25rem" weight="duotone" className="text-brand" aria-hidden="true" />Deliver to {loc.district} · {loc.area}</span>
              <LiquidButton type="button" variant="soft" bare size="none" onClick={() => setPlace(true)} className="h-8 px-3 text-sm [--text:var(--brand)]">Change</LiquidButton>
            </div>
            <label className="cart-rise flex items-center gap-3 px-1 text-sm font-semibold" style={rise(1)}>
              <input
                type="checkbox"
                checked={allSelected}
                ref={(el) => {
                  if (el) el.indeterminate = !allSelected && selectedLines.length > 0;
                }}
                onChange={(e) => setAllSelected(e.target.checked)}
                className="size-5 accent-[var(--brand)]"
              />
              Select all ({lines.length})
            </label>
            {parcelsAll.map((parcel, i) => {
              const seller = sellers.find((s) => s.slug === parcel.sellerSlug);
              return (
                <section key={parcel.sellerSlug} aria-label={`Parcel ${i + 1}`} data-parcel className="cart-rise overflow-hidden rounded-card border border-line" style={rise(i + 2)}>
                  <header className="flex flex-wrap items-center justify-between gap-2 bg-page px-4 py-2.5 text-[0.8125rem]">
                    <span className="flex items-center gap-2 font-semibold">
                      <Link href={`/s/${parcel.sellerSlug}`} className="hover:underline">{seller?.name ?? parcel.sellerSlug}</Link>
                      {seller?.verified && <span className="flex items-center gap-1 font-medium text-success"><SealCheck size="0.9375rem" weight="fill" aria-hidden="true" />Verified</span>}
                    </span>
                    <span className="text-muted">Parcel {i + 1} · arrives {eta}</span>
                  </header>
                  <ul className="divide-y divide-line bg-surface">
                    {parcel.lines.map((l) => (
                      <CartRow key={lineKey(l.item)} line={l} selected={!unselected.includes(lineKey(l.item))} />
                    ))}
                  </ul>
                </section>
              );
            })}
          </div>
          <aside className="cart-rise space-y-4 lg:sticky lg:top-4" style={rise(2)}>
            {summary}
            {trust}
          </aside>
        </div>
        {savedSection}
        {recsRow}
      </div>
    );
  }

  const showMobileBar = intro === "done" && items.length > 0;
  return (
    <div className={`container-page space-y-6 py-6 ${showMobileBar ? "pb-28 lg:pb-6" : ""}`}>
      <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Cart" }]} />
      <h1 className="text-[2.125rem] md:text-[2.5rem]">
        My cart{mounted && totalQty > 0 && <span className="text-muted"> · {totalQty} {totalQty === 1 ? "item" : "items"}</span>}
      </h1>
      {body}
      <LocationPicker open={place} onOpenChange={setPlace} />
      {showMobileBar && (
        <div data-mobile-bar className="fixed inset-x-0 bottom-0 z-30 flex items-center justify-between gap-3 border-t border-line bg-surface px-4 py-3 shadow-float lg:hidden">
          <div>
            <div className="eyebrow text-muted">Pay on delivery</div>
            <Money amount={sum.total} className="text-xl font-extrabold" />
          </div>
          <LiquidButton type="button" variant="primary" size="lg" onClick={proceed}>Proceed to checkout</LiquidButton>
        </div>
      )}
      {exiting && (
        <div data-cart-exit className="fixed inset-0 z-[80] grid place-items-center bg-page/85 backdrop-blur-sm" role="status" aria-label="Heading to checkout">
          <CartAnimation mode="exit" onDone={() => router.push("/checkout")} />
        </div>
      )}
    </div>
  );
}
