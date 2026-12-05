const TAKA = "৳";

/** South-Asian grouping: 482350 -> "4,82,350". */
export function groupSouthAsian(n: number): string {
  const sign = n < 0 ? "-" : "";
  const [intPart = "0", frac] = Math.abs(n).toFixed(Number.isInteger(n) ? 0 : 2).split(".");
  const last3 = intPart.slice(-3);
  const rest = intPart.slice(0, -3);
  const grouped = rest ? `${rest.replace(/\B(?=(\d{2})+(?!\d))/g, ",")},${last3}` : last3;
  return sign + grouped + (frac ? `.${frac}` : "");
}

export function formatMoney(n: number): string {
  return `${n < 0 ? "-" : ""}${TAKA}${groupSouthAsian(Math.abs(n))}`;
}

const TZ = "Asia/Dhaka";

function parts(d: Date, opts: Intl.DateTimeFormatOptions) {
  const out: Record<string, string> = {};
  for (const p of new Intl.DateTimeFormat("en-GB", { timeZone: TZ, hour12: false, ...opts }).formatToParts(d)) {
    out[p.type] = p.value;
  }
  return out;
}

/** "9 Nov 2026" */
export function formatDate(input: string | Date): string {
  const p = parts(new Date(input), { day: "numeric", month: "short", year: "numeric" });
  return `${p.day} ${p.month} ${p.year}`;
}

/** "9 Nov, 10:12" */
export function formatDateTime(input: string | Date): string {
  const p = parts(new Date(input), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  return `${p.day} ${p.month}, ${p.hour}:${p.minute}`;
}

export function discountPercent(price: number, oldPrice?: number): number {
  if (!oldPrice || oldPrice <= price) return 0;
  return Math.round(((oldPrice - price) / oldPrice) * 100);
}

/** A shop's percentages: a dash while there is nothing to work them out from. */
export function shopPercent(value: number, hasData: boolean): string {
  return value > 0 || hasData ? `${value}%` : "–";
}
