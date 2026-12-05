import { getHomeData } from "@/lib/api";
import { ProductCard } from "@/components/product/ProductCard";
import { TrustStrip } from "@/components/layout/trust-strip";
import { Footer, FooterCompact } from "@/components/layout/footer";
import { UtilityBar } from "@/components/layout/utility-bar";
import { Logo } from "@/components/ui/logo";
import { FlashCountdown } from "@/components/countdown/FlashCountdown";
import { Button } from "@/components/ui/button";
import { Money } from "@/components/ui/money";
import { Check } from "@/components/ui/icons";
import { StatusChip, OrderTimeline, RadioCard, EmptyState } from "@/components/ui/primitives";
import { ProductCardSkeleton } from "@/components/product/ProductCardSkeleton";
import { Accordion, Breadcrumb, RatingHistogram, SpecTable, Tabs } from "@/components/ui/overlays";
import { DevInteractive } from "./interactive";

export const metadata = { title: "UI kit", robots: { index: false } };

const events = [
  { key: "confirmed", label: "Confirmed", at: "2026-11-09T04:12:00Z" },
  { key: "packed", label: "Packed", at: "2026-11-09T08:40:00Z" },
  { key: "with-courier", label: "With courier", at: "2026-11-09T12:05:00Z" },
  { key: "out-for-delivery", label: "Out for delivery" },
  { key: "delivered", label: "Delivered" },
] as const;

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="eyebrow text-muted">{title}</h2>
      <div className="rounded-card border border-line bg-surface p-5">{children}</div>
    </section>
  );
}

export default async function DevUiPage() {
  const home = await getHomeData();
  const [first, second, third] = home.flashProducts;
  return (
    <div className="bg-page">
      <div className="container-page space-y-8 py-8">
        <h1 className="text-4xl">UI kit</h1>
        <Block title="Logo">
          <div className="flex gap-6"><Logo /><span className="rounded-lg bg-slate-deep p-3"><Logo variant="dark" /></span></div>
        </Block>
        <Block title="Buttons"><div className="flex flex-wrap gap-3">
          <Button>Primary</Button><Button variant="dark">Dark</Button><Button variant="outline">Outline</Button><Button disabled>Disabled</Button>
          <span className="rounded-lg bg-slate p-2"><Button variant="outlineLight">On slate</Button></span>
        </div></Block>
        <Block title="Status chips"><div className="flex flex-wrap gap-2">
          <StatusChip tone="success"><Check size={12} weight="bold" aria-hidden="true" />Delivered</StatusChip><StatusChip tone="warning">Packed</StatusChip><StatusChip tone="danger">Return in progress</StatusChip><StatusChip tone="brand">Pay on delivery <Money amount={1350} /></StatusChip>
        </div></Block>
        <Block title="Countdown"><div className="flex items-center gap-6"><FlashCountdown endsAt={home.flashSale.endsAt} size="sm" /><FlashCountdown endsAt={home.flashSale.endsAt} /><FlashCountdown endsAt={home.flashSale.endsAt} size="lg" /></div></Block>
        <Block title="Product cards">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {first && <ProductCard product={first} />}
            {second && <ProductCard product={second} variant="flash" />}
            {third && <ProductCard product={third} />}
            <ProductCardSkeleton />
          </div>
        </Block>
        <Block title="Trust strip"><TrustStrip /></Block>
        <Block title="Order timeline">
          <div className="grid gap-8 md:grid-cols-[1fr_2fr]">
            <OrderTimeline events={[...events]} />
            <OrderTimeline events={[...events]} orientation="horizontal" />
          </div>
        </Block>
        <Block title="Radio cards"><div className="grid gap-3 md:grid-cols-3">
          <RadioCard selected title="Cash on delivery" description="Pay each rider when your parcel arrives." />
          <RadioCard disabled title="bKash" badge="Coming later" />
          <RadioCard title="Unselected" description="Hover state" />
        </div></Block>
        <Block title="Interactive: stepper, segmented, drawer, modal, toast"><DevInteractive /></Block>
        <Block title="Tabs, accordion, breadcrumb">
          <div className="space-y-5">
            <Breadcrumb items={[{ label: "Home", href: "/" }, { label: "Electronics", href: "/c/electronics" }, { label: "Wireless earbuds" }]} />
            <Tabs tabs={[{ value: "a", label: "Description", content: "About this product" }, { value: "b", label: "Specifications", content: "Spec table" }]} />
            <Accordion items={[{ q: "When do I pay?", a: "Pay the delivery rider in cash after the product is in your hands. No advance payment." }]} />
          </div>
        </Block>
        <Block title="Spec table and rating histogram"><div className="grid gap-6 md:grid-cols-2">
          <SpecTable rows={[{ label: "Bluetooth", value: "5.3" }, { label: "Battery", value: "7 h / 30 h" }, { label: "Charging", value: "USB Type-C" }]} />
          <RatingHistogram score={4.7} total={128} counts={[92, 24, 8, 3, 1]} />
        </div></Block>
        <Block title="Empty state"><EmptyState title="Nothing here yet" body="Save items you like and they will show up here." /></Block>
      </div>
      <UtilityBar />
      <Footer />
      <FooterCompact />
    </div>
  );
}
