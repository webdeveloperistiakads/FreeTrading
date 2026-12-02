/** The dashboard figures. The server counts them (the stats and the return summary); only the shapes are made here. */
import type { SellerStats } from "@/lib/api/seller";

export interface DaySales {
  day: string;
  poisha: number;
}

/** The seven days of the stats, oldest first, today last. Null when the shop member may not see money. */
export function salesByDay(days: SellerStats["last_7_days"]): DaySales[] | null {
  if (days.length === 0 || days.some((d) => d.sales_poisha === null)) return null;
  return days.map((d) => ({ day: d.day, poisha: d.sales_poisha ?? 0 }));
}

/** Parcels placed in the seven days (cancelled left out). */
export const weekOrders = (days: SellerStats["last_7_days"]): number => days.reduce((sum, d) => sum + d.orders, 0);

/** Return requests (not rejected) for every 100 orders of the same 30 days. Null when there is nothing to divide by. */
export function returnRate(returns: number, orders30: number): number | null {
  if (orders30 <= 0) return null;
  return Math.round((returns / orders30) * 1000) / 10;
}
