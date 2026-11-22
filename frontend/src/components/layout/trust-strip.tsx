import { BadgeCheck, Banknote, RotateCcw, Truck } from "lucide-react";
import { t } from "@/lib/messages";

const icons = [BadgeCheck, Banknote, RotateCcw, Truck];

export function TrustStrip() {
  return (
    <section aria-label="Why shop with Freya Trading" className="grid gap-4 rounded-card border border-line bg-surface p-5 sm:grid-cols-2 lg:grid-cols-4">
      {t.trust.map((item, i) => {
        const Icon = icons[i] ?? BadgeCheck;
        return (
          <div key={item.title} className="flex gap-3">
            <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-brand">
              <Icon size={22} strokeWidth={1.6} aria-hidden="true" />
            </span>
            <div>
              <h3 className="font-sans text-sm font-bold tracking-normal">{item.title}</h3>
              <p className="mt-0.5 text-[13px] leading-snug text-muted">{item.body}</p>
            </div>
          </div>
        );
      })}
    </section>
  );
}
