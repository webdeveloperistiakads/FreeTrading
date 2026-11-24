import { Link } from "@/lib/view-transitions";
import { Logo } from "@/components/ui/logo";
import { Check, LockSimple } from "@/components/ui/icons";
import { cn } from "@/lib/utils";

const steps = ["Cart", "Delivery & payment", "Confirm"];

/** Minimal checkout header: logo, 3-step progress, secure-checkout note. */
export function CheckoutHeader({ step }: { step: 1 | 2 | 3 }) {
  return (
    <header className="border-b border-line bg-surface">
      <div className="container-page flex h-[4.5rem] items-center justify-between gap-4">
        <Link href="/" aria-label="Freya Trading home"><Logo /></Link>
        <ol className="hidden items-center gap-3 sm:flex" aria-label="Checkout progress">
          {steps.map((s, i) => {
            const n = i + 1;
            const done = n < step;
            const current = n === step;
            return (
              <li key={s} aria-current={current ? "step" : undefined} className="flex items-center gap-3">
                <span className={cn("flex size-7 items-center justify-center rounded-full text-xs font-bold", done || current ? "bg-brand text-white" : "bg-black/8 text-muted")}>
                  {done ? <Check size="0.875rem" weight="bold" aria-hidden="true" /> : n}
                </span>
                <span className={cn("text-sm font-semibold", !current && !done && "text-muted")}>{s}</span>
                {n < steps.length && <span className={cn("h-0.5 w-8", done ? "bg-brand" : "bg-line")} aria-hidden="true" />}
              </li>
            );
          })}
        </ol>
        <span className="flex items-center gap-1.5 text-sm font-semibold text-muted"><LockSimple size="1.125rem" weight="fill" aria-hidden="true" /> Secure checkout</span>
      </div>
    </header>
  );
}
