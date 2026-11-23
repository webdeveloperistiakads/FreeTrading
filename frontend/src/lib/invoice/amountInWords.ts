const ones = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"];
const tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"];

function below100(n: number): string {
  if (n < 20) return ones[n] as string;
  const t = tens[Math.floor(n / 10)] as string;
  return n % 10 ? `${t}-${ones[n % 10]}` : t;
}

function below1000(n: number): string {
  const h = Math.floor(n / 100);
  const r = n % 100;
  return [h ? `${ones[h]} hundred` : "", r ? below100(r) : ""].filter(Boolean).join(" ");
}

/** Whole number in the South Asian system (thousand, lakh, crore): 1210 -> "one thousand two hundred ten". */
export function wholeInWords(n: number): string {
  if (n === 0) return "zero";
  const parts: string[] = [];
  const crore = Math.floor(n / 10_000_000);
  const lakh = Math.floor((n % 10_000_000) / 100_000);
  const thousand = Math.floor((n % 100_000) / 1000);
  const rest = n % 1000;
  if (crore) parts.push(`${wholeInWords(crore)} crore`);
  if (lakh) parts.push(`${below100(lakh)} lakh`);
  if (thousand) parts.push(`${below100(thousand)} thousand`);
  if (rest) parts.push(below1000(rest));
  return parts.join(" ");
}

/** "One thousand two hundred ten taka only." / "... taka and fifty paisa only." */
export function amountInWords(amount: number): string {
  const total = Math.round(Math.abs(amount) * 100);
  const taka = Math.floor(total / 100);
  const paisa = total % 100;
  const words = `${wholeInWords(taka)} taka${paisa ? ` and ${wholeInWords(paisa)} paisa` : ""} only.`;
  return words.charAt(0).toUpperCase() + words.slice(1);
}
