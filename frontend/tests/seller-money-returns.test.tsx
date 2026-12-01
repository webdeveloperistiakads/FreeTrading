import { renderToString } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { PayoutsBody, type Payouts } from "@/components/seller/PayoutsPage";
import { ApprovalCard, ReturnsTable } from "@/components/seller/ReturnViews";
import type { LedgerEntry, Payout } from "@/lib/api/seller";
import type { Return } from "@/lib/api/returns";
import { movementName, paidSoFar, signed } from "@/lib/seller/money";

vi.mock("next/navigation", () => ({ useRouter: () => ({}), usePathname: () => "/seller/payouts" }));
vi.mock("@/lib/view-transitions", () => ({ Link: (props: React.ComponentProps<"a">) => <a {...props} /> }));

const clean = (page: string) => page.replaceAll("<!-- -->", "");
const entry = (over: Partial<LedgerEntry>): LedgerEntry => ({ id: "e1", type: "sale", amount_poisha: 125_000, amount_display: "Tk 1,250", balance_after_poisha: 125_000, balance_after_display: "Tk 1,250", available_at: "2026-12-05T00:00:00Z", is_available: false, note: null, order_number: "FT-100-A", created_at: "2026-11-28T00:00:00Z", ...over });
const payout = (over: Partial<Payout>): Payout => ({ id: "p1", amount_poisha: 200_000, amount_display: "Tk 2,000", method: "bkash", account_name: "Glow", account_number: "••••5678", bank_name: null, branch: null, routing_number: null, status: "paid", reference: "TRX1", failure_reason: null, run_date: "2026-11-22", paid_at: null, created_at: "2026-11-22T00:00:00Z", seller_id: "s", shop_name: "Glow Mart", ...over });
const data: Payouts = {
  balance: { total_poisha: 500_000, total_display: "Tk 5,000", available_poisha: 420_000, available_display: "Tk 4,200", pending_poisha: 80_000, pending_display: "Tk 800", minimum_payout_poisha: 70_000, minimum_payout_display: "Tk 700" },
  account: { id: "a", type: "bkash", account_name: "Glow", account_number_masked: "••••5678", bank_name: null, branch: null, routing_number: null, is_default: true, verified: true },
  onTheWay: { count: 3, more: false, poisha: 337_500 },
  paid: 200_000,
  movements: { items: [entry({}), entry({ id: "e2", type: "refund", amount_poisha: -62_500, amount_display: "-Tk 625" }), entry({ id: "e3", type: "commission", amount_poisha: 6_250, amount_display: "Tk 62.50" })], next_cursor: null },
  payouts: { items: [payout({})], next_cursor: null },
};
const body = (d: Payouts) => clean(renderToString(<PayoutsBody data={d} busy={null} onMoreMovements={() => undefined} onMorePayouts={() => undefined} />));

describe("payouts", () => {
  it("names movements, writes the sign and adds only paid payouts", () => {
    expect(movementName(entry({ type: "commission", amount_poisha: 10 }))).toBe("Commission given back");
    expect(movementName(entry({ type: "commission", amount_poisha: -10 }))).toBe("Freya commission");
    expect(signed(entry({}))).toBe("+Tk 1,250");
    expect(paidSoFar([payout({}), payout({ status: "failed" })])).toBe(200_000);
  });

  it("shows three tiles, the masked account, the minimum and both tables", () => {
    const page = body(data);
    expect(page.match(/data-tile=/g)).toHaveLength(3);
    expect(page).toContain("bKash ••••5678");
    expect(page).toContain("Tk 3,375");
    expect(page).toContain("3 orders not yet delivered, after commission");
    expect(page).toContain("Minimum payout:");
    expect(page).toContain("Tk 700");
    expect(page).toContain("+Tk 1,250");
    expect(page).toContain("-Tk 625");
    expect(page).toContain("Commission given back");
    expect(page).toContain(">Paid</span>");
    expect(page).not.toMatch(/weekly|every week|next payout/i); // the API gives no schedule
    expect(page).not.toMatch(/statement|\.pdf/i);
  });

  it("shows only the count when the money cannot be added up, and hides what is unknown", () => {
    const page = body({ ...data, onTheWay: { count: 1, more: false, poisha: null }, paid: null });
    expect(page).toContain("1 order not yet delivered");
    expect(page).not.toContain('data-tile="paid"');
    expect(body({ ...data, onTheWay: null })).not.toContain('data-tile="on-the-way"');
  });
});

const request: Return = { number: "RT-7", order_number: "FT-100", seller_order_number: "FT-100-A", shop_name: "Glow Mart", status: "requested", reason: "damaged", description: "Torn", resolution: "refund", refund_method: "bkash", items: [{ order_item_id: "i1", name: "Leather wallet", qty: 1, refund_poisha: 62_500, refund_display: "Tk 625" }] as Return["items"], refund_total_poisha: 62_500, refund_total_display: "Tk 625", decision_reason: null, pickup_courier: null, pickup_tracking_code: null, pickup_error: null, seller_deadline: "2026-12-03T04:00:00Z", created_at: "2026-12-01T04:00:00Z", received_at: null, photo_count: 1 };

describe("returns", () => {
  it("lists request, customer, product, reason and a status in words", () => {
    const page = clean(renderToString(<ReturnsTable returns={[request]} customers={{ "FT-100-A": "Nadia Rahman" }} onOpen={() => undefined} />));
    expect(page.match(/<th scope="col"/g)).toHaveLength(5);
    for (const text of ["RT-7", "Nadia Rahman", "Leather wallet × 1", "It arrived damaged", "Waiting for a decision", "Decide by"]) expect(page).toContain(text);
    expect(page).toContain('href="/seller/returns/RT-7"');
  });

  it("explains what approval does", () => {
    expect(renderToString(<ApprovalCard />)).toContain("When a return is approved");
  });
});
