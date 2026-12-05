/** Small pure helpers of the Seller Center screens. Money is poisha, days are Dhaka days. */

const TZ = "Asia/Dhaka";

/** The same text the server makes: 125000 -> "Tk 1,250", 125050 -> "Tk 1,250.50". Only for sums made here. */
export function tk(poisha: number): string {
  const text = (Math.abs(poisha) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${poisha < 0 ? "-" : ""}Tk ${text.replace(/\.00$/, "")}`;
}

/** "2026-12-01" for the Dhaka day of a moment. */
export const dhakaDay = (moment: string | Date): string =>
  new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(moment));

export const dayName = (day: string, style: "short" | "long" = "short"): string =>
  new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", weekday: style }).format(new Date(`${day}T00:00:00Z`));

/** A text message the shop got, as a short line: no sender, no web address. "Freya Trading: new order X. Confirm it at https://..." -> "New order X." */
export function tidyMessage(text: string): string {
  const plain = text
    .replace(/^Freya Trading:\s*/i, "")
    .replace(/\s*(?:Confirm|Open) it at\s*https?:\/\/\S+/gi, "")
    .replace(/:\s*https?:\/\/\S+/gi, ".")
    .replace(/\s*https?:\/\/\S+/gi, "")
    .replace(/\s+/g, " ")
    .trim();
  return plain.charAt(0).toUpperCase() + plain.slice(1);
}

export function greeting(now: Date): string {
  const hour = Number(new Intl.DateTimeFormat("en-GB", { timeZone: TZ, hour: "2-digit", hourCycle: "h23" }).format(now));
  return hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
}
