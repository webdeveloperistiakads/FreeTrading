/** The Payouts screen: words and sums made only from what the money calls answer. */
import type { LedgerEntry, ParcelStatus, Payout } from "@/lib/api/seller";
import type { Tone } from "./orders";

/** Parcels whose money is still coming. */
export const NOT_DELIVERED: readonly ParcelStatus[] = ["pending", "confirmed", "packed", "handed_to_courier", "out_for_delivery"];

/** Most orders read one by one to add up the expected money. Above this only the count is shown. */
export const WAY_DETAIL_LIMIT = 100;

const WHAT: Record<LedgerEntry["type"], string> = {
  sale: "Sale",
  commission: "Freya commission",
  delivery_fee: "Delivery fee",
  refund: "Refund to the customer",
  adjustment: "Correction by Freya",
  payout: "Payout to you",
  subscription_fee: "Plan fee",
};

/** Commission that comes back (a plus) happens when money is returned to a customer. */
export const movementName = (e: Pick<LedgerEntry, "type" | "amount_poisha">) => (e.type === "commission" && e.amount_poisha > 0 ? "Commission given back" : WHAT[e.type]);

/** "+Tk 625" or "-Tk 62.50": the sign is written, so the colour is never the only sign. */
export const signed = (e: Pick<LedgerEntry, "amount_poisha" | "amount_display">) => (e.amount_poisha > 0 ? `+${e.amount_display.replace(/^\+/, "")}` : e.amount_display);

export const paidSoFar = (payouts: Pick<Payout, "status" | "amount_poisha">[]) => payouts.filter((p) => p.status === "paid").reduce((sum, p) => sum + p.amount_poisha, 0);

export const PAYOUT_PILL: Record<Payout["status"], [string, Tone]> = {
  pending: ["Waiting", "warning"],
  processing: ["Being sent", "brand"],
  paid: ["Paid", "success"],
  failed: ["Failed", "danger"],
};
