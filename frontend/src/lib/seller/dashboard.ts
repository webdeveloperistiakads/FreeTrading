/** The dashboard figures, worked out only from what the Seller Center API answers. */
import type { SellerOrderDetail, SellerOrderRow } from "@/lib/api/seller";
import type { Return } from "@/lib/api/returns";
import { dhakaDay } from "./format";

/** Most order details read to add up the week's sales. Above this the tile and chart are hidden: no part sums. */
export const WEEK_DETAIL_LIMIT = 100;

const DAY = 86_400_000;

/** The last `count` Dhaka days, oldest first, today last. */
export const lastDays = (now: Date, count = 7): string[] =>
  Array.from({ length: count }, (_, i) => dhakaDay(new Date(now.getTime() - (count - 1 - i) * DAY)));

/** Orders of the last 7 days that were not cancelled (the same rule as the server's own figures). */
export function weekOrders(orders: SellerOrderRow[], now: Date): SellerOrderRow[] {
  const days = new Set(lastDays(now));
  return orders.filter((o) => o.status !== "cancelled" && days.has(dhakaDay(o.placed_at)));
}

export interface DaySales {
  day: string;
  poisha: number;
}

/** Goods value after discount per day: what the server calls sales. */
export function salesByDay(details: Pick<SellerOrderDetail, "placed_at" | "subtotal_poisha" | "discount_poisha">[], now: Date): DaySales[] {
  return lastDays(now).map((day) => ({
    day,
    poisha: details.filter((d) => dhakaDay(d.placed_at) === day).reduce((sum, d) => sum + d.subtotal_poisha - d.discount_poisha, 0),
  }));
}

/** Return requests (not rejected) of the last 30 days for every 100 orders of the same days. Null when there is nothing to divide by. */
export function returnRate(returns: Pick<Return, "status" | "created_at">[], orders30: number, now: Date): number | null {
  if (orders30 <= 0) return null;
  const days = new Set(lastDays(now, 30));
  const count = returns.filter((r) => r.status !== "rejected" && days.has(dhakaDay(r.created_at))).length;
  return Math.round((count / orders30) * 1000) / 10;
}

/** Is a moment older than the first of the last `days` days? */
export const olderThan = (days: number, now: Date) => {
  const first = lastDays(now, days)[0]!;
  return (moment: string) => dhakaDay(moment) < first;
};
