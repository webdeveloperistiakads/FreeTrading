"use client";

import { isRated, reviewsLabel } from "@/lib/rating";
import { SaveButton } from "@/components/product/save-button";
import { requireAuth } from "@/lib/auth/gate";
import { Link } from "@/lib/view-transitions";
import { useTransitionRouter } from "@/lib/view-transitions";
import { addToCartWithFeedback } from "@/lib/cart-actions";
import { LocationPicker } from "@/components/ui/location-picker";
import { useEffect, useMemo, useState } from "react";
import { discountPercent, formatMoney, shopPercent } from "@/lib/format";
import { DropdownSelect, type SelectOption } from "@/components/ui/dropdown";
import { deliveryFee, deliveryFees, etaLabel, maxQty, stockPercent } from "@/lib/pricing";
import { fmt, t } from "@/lib/messages";
import { placeholders, site } from "@/config/site";
import { useCart, useLocation } from "@/lib/stores";
import { Money, MoneyText } from "@/components/ui/money";
import { Photo } from "@/components/ui/photo";
import { FlashCountdown } from "@/components/countdown/FlashCountdown";
import { Button, ButtonLink } from "@/components/ui/button";
import { Modal, useToast } from "@/components/ui/overlays";
import { QuantityStepper, StatusChip } from "@/components/ui/primitives";
import { ArrowCounterClockwise, FeatureIcon, Lightning, MapPin, Money as MoneyIcon, Play, SealCheck, ShieldCheck, Star, Truck } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import type { Product, Seller } from "@/types";
import { LiquidButton } from "@/components/ui/LiquidButton";

/* ---------------------------------- Gallery ---------------------------------- */
function Gallery({ product, variantImage }: { product: Product; variantImage?: string }) {
  const images = useMemo(() => {
    const extra = (product.variants ?? []).map((v) => v.image).filter((x): x is string => Boolean(x) && !product.images?.includes(x as string));
    return [...(product.images ?? []), ...extra];
  }, [product]);
  const [active, setActive] = useState(0);
  const [zoom, setZoom] = useState<{ x: number; y: number } | null>(null);
  const [video, setVideo] = useState(false);
  const off = discountPercent(product.price, product.oldPrice);

  useEffect(() => {
    if (!variantImage) return;
    const i = images.indexOf(variantImage);
    if (i >= 0) setActive(i);
  }, [variantImage, images]);

  return (
    <div className="space-y-3">
      <div
        className="relative aspect-square overflow-hidden rounded-card border border-line bg-surface"
        data-fly-source
        style={{ viewTransitionName: `product-${product.slug}`, viewTransitionClass: "product-img" } as React.CSSProperties}
        onMouseMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setZoom({ x: ((e.clientX - r.left) / r.width) * 100, y: ((e.clientY - r.top) / r.height) * 100 });
        }}
        onMouseLeave={() => setZoom(null)}
      >
        <div className="size-full transition-transform duration-150" style={zoom ? { transform: "scale(1.8)", transformOrigin: `${zoom.x}% ${zoom.y}%` } : undefined}>
          <Photo src={images[active]} alt={`${product.title} photo ${active + 1}`} sizes="(max-width:1024px) 100vw, 480px" priority className="size-full bg-white" fit="contain" />
        </div>
        {off > 0 && <span className="absolute left-3 top-3 rounded-full bg-brand px-3 py-1 text-xs font-bold text-white">-{off}%</span>}
        <div className="absolute bottom-3 left-3 flex gap-2">
          <span className="flex items-center gap-1 rounded-full bg-overlay/85 px-2.5 py-1 text-[0.6875rem] font-semibold text-white"><SealCheck size="0.875rem" weight="fill" aria-hidden="true" /> Authentic</span>
          <span className="rounded-full bg-success px-2.5 py-1 text-[0.6875rem] font-semibold text-white">COD available</span>
        </div>
      </div>
      <ul className="flex gap-2 overflow-x-auto no-scrollbar" aria-label="Product photos">
        {images.slice(0, 4).map((src, i) => (
          <li key={src}>
            <LiquidButton type="button" variant="soft" bare size="none" onClick={() => setActive(i)} aria-label={`Show photo ${i + 1}`} aria-current={i === active} className={cn("block size-16 overflow-hidden rounded-lg border-2 p-0 md:size-[4.5rem]", i === active ? "border-brand" : "border-line")}>
              <Photo src={src} alt="" sizes="72px" className="size-full" />
            </LiquidButton>
          </li>
        ))}
        <li>
          <LiquidButton type="button" variant="soft" bare size="none" onClick={() => setVideo(true)} aria-label="Play product video" className="relative block size-16 overflow-hidden rounded-lg border-2 border-line p-0 md:size-[4.5rem]">
            <Photo src={images[1] ?? images[0]} alt="" sizes="72px" className="size-full" />
            <span className="absolute inset-0 flex items-center justify-center bg-overlay/45 text-white"><Play size="1.375rem" weight="fill" aria-hidden="true" /></span>
          </LiquidButton>
        </li>
      </ul>
      <Modal open={video} onOpenChange={setVideo} title="Product video">
        <Photo src={images[0]} alt="" className="aspect-video rounded-card" />
        <p className="mt-3 text-sm text-muted">The product video will be added here.</p>
      </Modal>
    </div>
  );
}

function Sidebar({ product, seller }: { product: Product; seller: Seller }) {
  const loc = useLocation();
  const [mounted, setMounted] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => setMounted(true), []);
  const district = mounted ? loc.district : "Dhaka";
  const area = mounted ? loc.area : "Uttara";
  const Row = ({ icon, title, children }: { icon: typeof Truck; title: string; children: React.ReactNode }) => (
    <li className="flex gap-3">
      <FeatureIcon icon={icon} />
      <div><div className="text-[0.9375rem] font-semibold">{title}</div><div className="text-[0.8125rem] text-muted">{children}</div></div>
    </li>
  );
  return (
    <aside className="pdp-side space-y-4" aria-label="Delivery and seller">
      <div className="rounded-card border border-line bg-surface p-5">
        <div className="eyebrow text-muted">Deliver to</div>
        <div className="mt-1 flex items-center justify-between gap-3">
          <span className="flex items-center gap-1.5 font-semibold"><MapPin size="1.25rem" weight="duotone" className="text-brand" aria-hidden="true" />{district} · {area}</span>
          <LiquidButton type="button" variant="soft" bare size="none" onClick={() => setOpen(true)} className="h-8 px-3 text-sm [--text:var(--brand)]">Change</LiquidButton>
        </div>
        <ul className="mt-5 space-y-4">
          <Row icon={Truck} title="Standard delivery">
            <MoneyText template="{fee}" money={{ fee: deliveryFee(district) }} /> · {district === "Dhaka" ? "Dhaka city" : district}, {etaLabel(district)}
            <br /><span className="text-xs">Outside Dhaka: <Money amount={deliveryFees.outside} />, {site.eta.outside}</span>
          </Row>
          <Row icon={MoneyIcon} title="Cash on delivery">Pay the rider when it arrives</Row>
          <Row icon={ArrowCounterClockwise} title={fmt(t.product.returnN, { n: product.returnDays })}>Change of mind accepted if unused and sealed</Row>
          {placeholders.warrantyTerms && <Row icon={ShieldCheck} title="Seller warranty">{placeholders.warrantyTerms}</Row>}
        </ul>
      </div>
      <div className="rounded-card border border-line bg-surface p-5">
        <div className="flex items-center gap-3">
          <span className="flex size-12 items-center justify-center rounded-full bg-strong font-display font-extrabold text-white">{seller.initials}</span>
          <div>
            <div className="font-semibold">{seller.name}</div>
            <div className="flex items-center gap-1 text-xs font-semibold text-success"><SealCheck size="1rem" weight="fill" aria-hidden="true" /> Verified · KYC checked</div>
          </div>
        </div>
        <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
          {[[shopPercent(seller.positivePct, seller.rating > 0), "Positive ratings"], [shopPercent(seller.shipsIn48hPct, Boolean(seller.ordersCount)), "Ships in 48 h"], [shopPercent(seller.returnRatePct, Boolean(seller.ordersCount)), "Return rate"]].map(([v, l]) => (
            <div key={l} className="rounded-lg bg-page px-1 py-2"><dd className="font-bold">{v}</dd><dt className="text-[0.6875rem] text-muted">{l}</dt></div>
          ))}
        </dl>
        <ButtonLink href={`/s/${seller.slug}`} variant="outline" className="mt-4 w-full">Visit store</ButtonLink>
      </div>
      <LocationPicker open={open} onOpenChange={setOpen} />
    </aside>
  );
}

/* ------------------------------------ Main ------------------------------------ */
export function ProductTop({ product, seller, flashEndsAt }: { product: Product; seller: Seller; flashEndsAt: string }) {
  const router = useTransitionRouter();
  const [busy, setBusy] = useState<"cart" | "buy" | null>(null);
  const add = useCart((s) => s.add);
  const [variantId, setVariantId] = useState(product.variants?.[0]?.id);
  const variant = product.variants?.find((v) => v.id === variantId);
  const limit = maxQty(product);
  // Stock is not tracked per colour in the mock data: a flash-sale product with little left shows "Only N left", the rest "In stock".
  const lowStock = product.flash && product.flash.left <= 5 ? product.flash.left : null;
  const variantOptions: SelectOption[] = (product.variants ?? []).map((v) => ({
    value: v.id,
    label: v.label,
    description: formatMoney(product.price),
    lead: <span className="dd-swatch" style={{ background: v.swatch }} aria-hidden="true" />,
    meta: <span className={lowStock ? "dd-tag-warn" : "dd-tag-ok"}>{lowStock ? `Only ${lowStock} left` : "In stock"}</span>,
  }));
  const [qty, setQty] = useState(1);
  const off = discountPercent(product.price, product.oldPrice);
  const save = product.oldPrice ? product.oldPrice - product.price : 0;

  const addToCart = () => add({ productId: product.id, variantId: variantId ?? product.defaultVariantId, qty }, limit);
  const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
  // The mock request takes a moment, so the button shows the loader and keeps its width.
  const onAdd = async () => {
    setBusy("cart");
    await wait(250);
    await addToCartWithFeedback(product, { variantId, qty, source: document.querySelector("[data-fly-source]") });
    setBusy(null);
  };
  const onBuy = async () => {
    setBusy("buy");
    await wait(250);
    if (!requireAuth({ type: "buy_now", productId: product.id, variantId, qty, preview: { title: product.title, image: product.images?.[0], price: product.price } })) { setBusy(null); return; }
    const result = await addToCart();
    if (!result.ok) {
      useToast.getState().push(result.message, "error");
      setBusy(null);
      return;
    }
    router.push("/checkout");
  };

  return (
    <>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)_20rem]">
        <Gallery product={product} variantImage={variant?.image} />

        <section className="pdp-info space-y-4" aria-label="Product details">
          <div>
            <Link href={`/s/${seller.slug}`} className="flex items-center gap-1.5 text-sm font-semibold text-muted hover:text-ink">
              {seller.name} · <span className="flex items-center gap-1 text-success"><SealCheck size="1rem" weight="fill" aria-hidden="true" />Verified seller</span>
            </Link>
            <h1 className="mt-2 text-[1.625rem] md:text-[1.875rem]">{product.title}</h1>
            <p className="mt-2 flex flex-wrap items-center gap-x-2 text-sm text-muted">
              {isRated(product) ? (
                <>
                  <Star size="1rem" weight="fill" className="text-star" aria-hidden="true" />
                  <b className="text-ink">{product.rating}</b> ·
                  <a href="#reviews" className="hover:underline">{reviewsLabel(product.reviewCount)}</a> ·
                </>
              ) : (
                <><a href="#reviews" className="hover:underline">No reviews yet</a> ·</>
              )}
              <a href="#questions" className="hover:underline">{product.questionCount} answered question{product.questionCount === 1 ? "" : "s"}</a>
            </p>
          </div>

          <div className="overflow-hidden rounded-card border border-line bg-surface">
            {product.flash && (
              <div className="flex items-center justify-between bg-brand px-4 py-2.5 text-white">
                <span className="flex items-center gap-1.5 text-sm font-bold"><Lightning size="1.125rem" weight="fill" aria-hidden="true" /> Flash sale</span>
                <span className="flex items-center gap-2 text-xs font-semibold">Ends in <FlashCountdown endsAt={flashEndsAt} size="sm" surface="onBrand" /></span>
              </div>
            )}
            <div className="p-4">
              <div className="flex flex-wrap items-baseline gap-3">
                <Money amount={product.price} className="text-4xl font-extrabold" />
                {product.oldPrice && product.oldPrice > product.price && <Money amount={product.oldPrice} className="text-lg text-muted line-through" />}
                {save > 0 && <StatusChip tone="success">Save <Money amount={save} />{off ? ` (${off}%)` : ""}</StatusChip>}
              </div>
              {product.flash && (
                <div className="mt-4">
                  <div className="h-2 overflow-hidden rounded-full bg-black/8" role="progressbar" aria-label="Sold" aria-valuenow={stockPercent(product.flash.sold, product.flash.left)} aria-valuemin={0} aria-valuemax={100}>
                    <div className="h-full rounded-full bg-brand" style={{ width: `${stockPercent(product.flash.sold, product.flash.left)}%` }} />
                  </div>
                  <p className="mt-1.5 text-[0.8125rem] font-semibold text-warning">{fmt(t.product.onlyLeft, { n: product.flash.left })}</p>
                </div>
              )}
            </div>
          </div>

          {product.variants && product.variants.length > 0 && (
            <div>
              <p className="mb-2 text-sm font-semibold" id="variant-label">Colour</p>
              <DropdownSelect
                aria-label="Colour"
                variant="field"
                width="trigger"
                value={variantId ?? ""}
                onValueChange={setVariantId}
                options={variantOptions}
                renderValue={(o) => {
                  const v = product.variants?.find((x) => x.id === o?.value);
                  return (
                    <>
                      <span className="dd-swatch" style={{ background: v?.swatch }} aria-hidden="true" />
                      <span>{v?.label}</span>
                    </>
                  );
                }}
              />
            </div>
          )}

          <div>
            <p className="mb-2 text-sm font-semibold">Quantity</p>
            <div className="flex flex-wrap items-center gap-3">
              <QuantityStepper value={qty} onChange={(n) => setQty(Math.min(limit, Math.max(1, n)))} max={limit} />
              {product.flash && <span className="text-[0.8125rem] text-muted">Max {product.flash.maxPerOrder} per order during flash sale</span>}
            </div>
          </div>

          <div className="hidden gap-3 sm:grid sm:grid-cols-2">
            <Button variant="outline" size="lg" loading={busy === "cart"} disabled={busy !== null} onClick={onAdd}>Add to cart</Button>
            <Button size="lg" loading={busy === "buy"} disabled={busy !== null} onClick={onBuy} className="flex-col gap-0 py-1 leading-tight">
              <span>Buy now</span><span className="text-[0.6875rem] font-medium opacity-90">Pay cash on delivery</span>
            </Button>
          </div>
          <SaveButton product={product} />
          <div className="flex flex-wrap gap-2 text-xs">
            <StatusChip tone="success">COD</StatusChip>
            <StatusChip>{fmt(t.product.returnN, { n: product.returnDays })}</StatusChip>
            <StatusChip>Refunds within 10 days</StatusChip>
          </div>
        </section>

        <Sidebar product={product} seller={seller} />
      </div>

      {/* Mobile sticky bar */}
      <div className="fixed inset-x-0 bottom-0 z-30 flex items-center gap-2 border-t border-line bg-surface p-3 shadow-float sm:hidden">
        <div className="mr-1"><Money amount={product.price} className="block text-lg font-extrabold" /><span className="text-[0.6875rem] text-muted">Cash on delivery</span></div>
        <Button variant="outline" className="flex-1" loading={busy === "cart"} disabled={busy !== null} onClick={onAdd}>Add to cart</Button>
        <Button className="flex-1" loading={busy === "buy"} disabled={busy !== null} onClick={onBuy}>Buy now</Button>
      </div>
    </>
  );
}

