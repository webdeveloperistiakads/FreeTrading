import { CalendarBlank, MapPin, MoneyBill } from "@/components/ui/icons";
import { Money } from "@/components/ui/money";
import { zoneEtaDays, type Zone } from "@/lib/pricing";
import "./order-success.css";

/** "Mon, 24 – Wed, 26 Nov" from the zone: 1–2 days inside Dhaka, 3–5 days outside. */
export function etaDatesLong(zone: Zone, from: Date): string {
  const [a, b] = zoneEtaDays(zone);
  const f = (d: Date, month: boolean) => new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", weekday: "short", day: "numeric", ...(month ? { month: "short" } : {}) }).format(d);
  return `${f(new Date(from.getTime() + a * 86400000), false)} – ${f(new Date(from.getTime() + b * 86400000), true)}`;
}

export function OrderFacts({ zone, placedAt, area, district, total, paidOnline }: { zone: Zone; placedAt: string; area: string; district: string; total: number; paidOnline?: boolean }) {
  return (
    <div className="os-facts os-fade" style={{ animationDelay: "1.65s" }}>
      <div className="os-fact">
        <span className="os-ico"><CalendarBlank size="1.125rem" aria-hidden="true" /></span>
        <div><small>Estimated delivery</small><b>{etaDatesLong(zone, new Date(placedAt))}</b></div>
      </div>
      <div className="os-fact">
        <span className="os-ico"><MapPin size="1.125rem" aria-hidden="true" /></span>
        <div><small>Delivering to</small><b>{area}, {district}</b></div>
      </div>
      <div className="os-fact">
        <span className="os-ico"><MoneyBill size="1.125rem" aria-hidden="true" /></span>
        <div><small>{paidOnline ? "Paid online" : "Pay on delivery"}</small><b><Money amount={total} />{paidOnline ? "" : " cash"}</b></div>
      </div>
    </div>
  );
}
