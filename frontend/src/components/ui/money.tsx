import { groupSouthAsian } from "@/lib/format";
import { cn } from "@/lib/utils";

/** The ৳ sign alone, in the font that actually has the glyph (see .taka in globals.css). */
export function Taka({ className }: { className?: string }) {
  return (
    <span className={cn("taka", className)} aria-hidden="true">
      ৳
    </span>
  );
}

/** Use for EVERY price on the site. Renders ৳ + South-Asian-grouped number. */
export function Money({ amount, className }: { amount: number; className?: string }) {
  const negative = amount < 0;
  return (
    <span className={cn("whitespace-nowrap", className)}>
      <span className="sr-only">{negative ? "minus " : ""}Taka </span>
      {negative && <span aria-hidden="true">-</span>}
      <Taka />
      {groupSouthAsian(Math.abs(amount))}
    </span>
  );
}

/**
 * Renders a message template such as "Delivery {dhaka} in Dhaka · {outside} outside",
 * turning each {token} found in `money` into a <Money />.
 */
export function MoneyText({ template, money }: { template: string; money: Record<string, number> }) {
  const parts = template.split(/(\{\w+\})/g);
  return (
    <>
      {parts.map((part, i) => {
        const key = /^\{(\w+)\}$/.exec(part)?.[1];
        const value = key === undefined ? undefined : money[key];
        return value === undefined ? <span key={i}>{part}</span> : <Money key={i} amount={value} />;
      })}
    </>
  );
}

/** A placeholder price such as ৳[AMOUNT]: keeps the sign styled and the bracketed text intact. */
export function MoneyPlaceholder({ label, className }: { label: string; className?: string }) {
  return (
    <span className={cn("whitespace-nowrap", className)}>
      <Taka />
      {label}
    </span>
  );
}

/** Renders a plain string, swapping every ৳ for the properly-fonted <Taka />. For free text such as chat replies. */
export function TakaText({ children }: { children: string }) {
  const parts = children.split("৳");
  return (
    <>
      {parts.map((part, i) => (
        <span key={i}>
          {i > 0 && <Taka />}
          {part}
        </span>
      ))}
    </>
  );
}
