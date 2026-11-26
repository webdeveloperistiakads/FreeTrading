/** The shapes /track-order draws (real data: lib/track.ts) and the returns eligibility checker, which is still a mock. */
export interface TrackStep {
  key: string;
  title: string;
  detail?: string;
  time?: string;
  state: "done" | "current" | "todo";
}
export interface TrackResult {
  id: string;
  items: number;
  headline: string;
  eta: string;
  chip: string;
  progress: number; // 0..1 along the route
  from: string;
  to: string;
  steps: TrackStep[];
}

export const BD_PHONE_RE = /^01[3-9]\d{8}$/;
/** The returns checker still uses made-up ids like FT-24A7K9. */
export const ORDER_ID_RE = /^FT-[A-Z0-9]{6}$/i;

/** Returns checker: ids FT-24A7K9 (5 days left), FT-OLD111 (expired), FT-GROC22 (groceries, not returnable). */
export interface Eligibility {
  state: "yes" | "expired" | "no" | "unknown";
  item?: string;
  message: string;
}
export async function checkEligibility(id: string): Promise<Eligibility> {
  await new Promise((r) => setTimeout(r, 500));
  switch (id.trim().toUpperCase()) {
    case "FT-24A7K9":
      return { state: "yes", item: "Wireless earbuds", message: "Yes, 5 days left. Return by Sun, 29 Nov." };
    case "FT-77B3Q2":
      return { state: "yes", item: "Cotton kurta (2)", message: "Yes, 12 days left. Fashion has 14 days." };
    case "FT-OLD111":
      return { state: "expired", item: "Desk lamp", message: "The 7-day return window ended on 12 Nov. Contact us if it arrived damaged." };
    case "FT-GROC22":
      return { state: "no", item: "Basmati rice 5 kg", message: "Groceries can be returned only if wrong, damaged or expired." };
    default:
      return { state: "unknown", message: "We could not find that order. Check the ID, or try FT-24A7K9." };
  }
}
