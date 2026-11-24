import { ArrowCounterClockwise, FeatureIcon, Money, SealCheck, Truck, type Icon } from "@/components/ui/icons";
import { t } from "@/lib/messages";
import { FloatCard } from "@/components/ui/float-card";

const icons: Icon[] = [SealCheck, Money, ArrowCounterClockwise, Truck];

export function TrustStrip() {
  return (
    <FloatCard seed="trust-strip" tilt={1.5}>
    <section aria-label="Why shop with Freya Trading" className="grid gap-5 rounded-card border border-line bg-surface p-5 sm:grid-cols-2 lg:grid-cols-4">
      {t.trust.map((item, i) => (
        <div key={item.title} className="flex gap-3">
          <FeatureIcon icon={icons[i] ?? SealCheck} />
          <div>
            <h3>{item.title}</h3>
            <p className="mt-0.5 text-[0.8125rem] leading-snug text-muted">{item.body}</p>
          </div>
        </div>
      ))}
    </section>
    </FloatCard>
  );
}
