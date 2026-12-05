import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { loadPayouts, PayoutsBody, type Payouts } from "@/components/seller/PayoutsPage";
import * as sellerApi from "@/lib/api/seller";
import { ReturnPanel } from "@/components/returns/ReturnPanel";
import { ApprovalCard, ReturnsTable } from "@/components/seller/ReturnViews";
import type { LedgerEntry, Payout } from "@/lib/api/seller";
import type { Return } from "@/lib/api/returns";
import { movementName, paidSoFar, signed } from "@/lib/seller/money";

vi.mock("next/navigation", () => ({ useRouter: () => ({}), usePathname: () => "/seller/payouts" }));
vi.mock("@/lib/view-transitions", () => ({ Link: (props: React.ComponentProps<"a">) => <a {...props} /> }));

const clean = (page: string) => page.replaceAll("<!-- -->", "");
const entry = (over: Partial<LedgerEntry>): LedgerEntry => ({ id: "e1", type: "sale", amount_poisha: 125_000, amount_display: "Tk 1,250", balance_after_poisha: 125_000, balance_after_display: "Tk 1,250", available_at: "2026-12-05T00:00:00Z", is_available: false, note: null, order_number: "FT-100-A", return_number: null, created_at: "2026-11-28T00:00:00Z", ...over });
const payout = (over: Partial<Payout>): Payout => ({ id: "p1", amount_poisha: 200_000, amount_display: "Tk 2,000", method: "bkash", account_name: "Glow", account_number: "••••5678", bank_name: null, branch: null, routing_number: null, status: "paid", reference: "TRX1", failure_reason: null, run_date: "2026-11-22", paid_at: null, created_at: "2026-11-22T00:00:00Z", seller_id: "s", shop_name: "Glow Mart", has_statement: false, ...over });
const data: Payouts = {
  balance: { total_poisha: 500_000, total_display: "Tk 5,000", available_poisha: 420_000, available_display: "Tk 4,200", pending_poisha: 80_000, pending_display: "Tk 800", minimum_payout_poisha: 70_000, minimum_payout_display: "Tk 700", on_the_way_poisha: 337_500, on_the_way_display: "Tk 3,375", on_the_way_orders: 3, payout_weekday: "sunday", next_payout_date: "2026-12-06" },
  account: { id: "a", type: "bkash", account_name: "Glow", account_number_masked: "••••5678", bank_name: null, branch: null, routing_number: null, is_default: true, verified: true },
  paid: 200_000,
  movements: { items: [entry({}), entry({ id: "e2", type: "refund", amount_poisha: -62_500, amount_display: "-Tk 625" }), entry({ id: "e3", type: "commission", amount_poisha: 6_250, amount_display: "Tk 62.50" })], next_cursor: null },
  payouts: { items: [payout({})], next_cursor: null },
};
const body = (d: Payouts) => clean(renderToString(<PayoutsBody data={d} busy={null} onMoreMovements={() => undefined} onMorePayouts={() => undefined} onStatement={() => undefined} />));

describe("payouts", () => {
  it("names movements, writes the sign and adds only paid payouts", () => {
    expect(movementName(entry({ type: "commission", amount_poisha: 10 }))).toBe("Commission given back");
    expect(movementName(entry({ type: "commission", amount_poisha: -10 }))).toBe("Freya commission");
    expect(signed(entry({}))).toBe("+Tk 1,250");
    expect(paidSoFar([payout({}), payout({ status: "failed" })])).toBe(200_000);
  });

  it("shows three tiles, the masked account, the minimum, the schedule and both tables", () => {
    const page = body(data);
    expect(page.match(/data-tile=/g)).toHaveLength(3);
    expect(page).toContain("bKash ••••5678");
    expect(page).toContain("Tk 3,375");
    expect(page).toContain("3 orders not yet delivered, after commission");
    expect(page).toContain("Minimum payout:");
    expect(page).toContain("Tk 700");
    expect(page).toContain(">Paid</span>");
    // the weekly day and the next date come from the server's setting, not from the page
    expect(page).toContain("Payouts are made every Sunday.");
    expect(page).toContain("Next payout 6 Dec 2026");
    expect(page).not.toMatch(/statement|\.pdf/i); // there is no statement to link to yet
  });

  it("links the statement of a payout that has one", () => {
    const page = body({ ...data, payouts: { items: [payout({ has_statement: true }), payout({ id: "p2" })], next_cursor: null } });
    expect(page.match(/>Statement PDF</g)).toHaveLength(1);
    expect(page).toContain('aria-label="Statement PDF of the payout of 22 Nov 2026"');
  });

  it("names the return on the money movements of a refunded return", () => {
    const page = body({ ...data, movements: { items: [entry({ id: "e3", type: "commission", amount_poisha: 6_250, return_number: "FT-R-000007" }), entry({})], next_cursor: null } });
    expect(page.match(/data-return/g)).toHaveLength(1);
    expect(page).toContain("Return FT-R-000007");
  });

  it("tells about money held for the return period, and nothing when none is", () => {
    expect(body(data)).toContain("Tk 800 more when the return period ends");
    expect(body({ ...data, balance: { ...data.balance, pending_poisha: 0, pending_display: "Tk 0" } })).not.toContain("return period");
  });

  it("leaves out what the server did not say, and what is unknown", () => {
    const page = body({ ...data, balance: { ...data.balance, next_payout_date: null, payout_weekday: "" }, paid: null });
    expect(page).not.toContain("Next payout");
    expect(page).not.toContain("Payouts are made every");
    expect(page).not.toContain('data-tile="paid"');
    expect(page).toContain("1 order not yet delivered".replace("1 order", "3 orders"));
    expect(body({ ...data, balance: { ...data.balance, on_the_way_orders: 1 } })).toContain("1 order not yet delivered");
  });
});

const request: Return = { number: "RT-7", order_number: "FT-100", seller_order_number: "FT-100-A", customer_name: "Nadia Rahman", shop_name: "Glow Mart", status: "requested", reason: "damaged", description: "Torn", resolution: "refund", refund_method: "bkash", items: [{ order_item_id: "i1", name: "Leather wallet", qty: 1, refund_poisha: 62_500, refund_display: "Tk 625" }] as Return["items"], refund_total_poisha: 62_500, refund_total_display: "Tk 625", decision_reason: null, pickup_courier: null, pickup_tracking_code: null, pickup_error: null, seller_deadline: "2026-12-03T04:00:00Z", created_at: "2026-12-01T04:00:00Z", received_at: null, photo_count: 1 };

describe("returns", () => {
  it("lists request, customer, product, reason and a status in words", () => {
    const page = clean(renderToString(<ReturnsTable returns={[request]} onOpen={() => undefined} />));
    expect(page.match(/<th scope="col"/g)).toHaveLength(5);
    for (const text of ["RT-7", "Nadia Rahman", "Leather wallet × 1", "It arrived damaged", "Waiting for a decision", "Decide by"]) expect(page).toContain(text);
    expect(page).toContain('href="/seller/returns/RT-7"');
  });

  it("explains what approval does", () => {
    expect(renderToString(<ApprovalCard />)).toContain("When a return is approved");
  });
});

describe("return drawer (found with the real API: the title showed twice, and the shop saw its own name)", () => {
  const detail = { ...request, photo_urls: [], can_approve: true, can_reject: true, can_receive: false, can_book_pickup: false } as unknown as Parameters<typeof ReturnPanel>[0]["data"];

  it("shows the title once and the customer's name instead of the shop's", () => {
    const page = clean(renderToString(<ReturnPanel inDrawer customer="Nadia Rahman" data={detail} />));
    expect(page).not.toContain("Return RT-7");
    expect(page).toContain("Nadia Rahman");
    expect(page).not.toContain("Glow Mart");
  });

  it("keeps the full heading and the shop name where the customer or admin reads it", () => {
    const page = clean(renderToString(<ReturnPanel data={detail} />));
    expect(page).toContain("Return RT-7");
    expect(page).toContain("Glow Mart");
  });
});

describe("loading the payouts (gap filled by the API: no reading of every open order)", () => {
  afterEach(() => vi.restoreAllMocks());

  it("reads the balance, the account, one page of movements and the payouts, and no orders", async () => {
    vi.spyOn(sellerApi, "fetchBalance").mockResolvedValue(data.balance);
    vi.spyOn(sellerApi, "listPayoutAccounts").mockResolvedValue([data.account!]);
    vi.spyOn(sellerApi, "fetchLedger").mockResolvedValue({ items: data.movements.items, next_cursor: null } as never);
    vi.spyOn(sellerApi, "fetchPayouts").mockResolvedValue({ items: data.payouts.items, next_cursor: null } as never);
    const orders = vi.spyOn(sellerApi, "listSellerOrders");
    const order = vi.spyOn(sellerApi, "fetchSellerOrder");
    const loaded = await loadPayouts();
    expect(loaded.balance.on_the_way_display).toBe("Tk 3,375");
    expect(loaded.paid).toBe(200_000);
    expect(loaded.account?.account_number_masked).toBe("••••5678");
    expect(orders).not.toHaveBeenCalled();
    expect(order).not.toHaveBeenCalled();
  });
});
