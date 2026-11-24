/** Mock data for /track-order and the returns eligibility checker. TODO(Phase 2): replace with the real API. */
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

const demo: Record<string, { phone: string; result: TrackResult }> = {
  "FT-24A7K9": {
    phone: "01712345678",
    result: {
      id: "FT-24A7K9",
      items: 1,
      headline: "Out for delivery",
      eta: "Arriving today, by 6 PM",
      chip: "On the way",
      progress: 0.72,
      from: "Seller, Mirpur",
      to: "You, Uttara",
      steps: [
        { key: "placed", title: "Order placed", time: "Mon, 9:12 AM", state: "done" },
        { key: "confirmed", title: "Confirmed by seller", time: "Mon, 10:40 AM", state: "done" },
        { key: "courier", title: "Handed to courier", detail: "Pathao · Tracking PT-88213045", time: "Mon, 4:05 PM", state: "done" },
        { key: "out", title: "Out for delivery", detail: "Rider Kamal · 01811-223344", time: "Today, 11:20 AM", state: "current" },
        { key: "delivered", title: "Delivered", detail: "Pay the rider ৳1,210 in cash", state: "todo" },
      ],
    },
  },
  "FT-77B3Q2": {
    phone: "01912345678",
    result: {
      id: "FT-77B3Q2",
      items: 2,
      headline: "Handed to courier",
      eta: "Arriving Thursday",
      chip: "In transit",
      progress: 0.35,
      from: "Seller, Chattogram",
      to: "You, Sylhet",
      steps: [
        { key: "placed", title: "Order placed", time: "Tue, 2:30 PM", state: "done" },
        { key: "confirmed", title: "Confirmed by seller", time: "Tue, 3:10 PM", state: "done" },
        { key: "courier", title: "Handed to courier", detail: "Steadfast · Tracking SF-4410977", time: "Wed, 10:15 AM", state: "current" },
        { key: "out", title: "Out for delivery", state: "todo" },
        { key: "delivered", title: "Delivered", state: "todo" },
      ],
    },
  },
};

export const BD_PHONE_RE = /^01[3-9]\d{8}$/;
export const ORDER_ID_RE = /^FT-[A-Z0-9]{6}$/i;

export async function lookupTracking(phone: string, id: string): Promise<TrackResult | null> {
  await new Promise((r) => setTimeout(r, 700));
  const hit = demo[id.trim().toUpperCase()];
  return hit && hit.phone === phone.trim() ? hit.result : null;
}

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
