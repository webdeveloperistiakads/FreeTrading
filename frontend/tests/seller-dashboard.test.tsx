import { renderToString } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { DashboardBody, type Dashboard } from "@/components/seller/DashboardView";
import { SellerRail } from "@/components/seller/SellerShell";
import type { Shop } from "@/lib/api/seller";
import { returnRate, salesByDay, weekOrders } from "@/lib/seller/dashboard";
import { mapLimit, readPages } from "@/lib/seller/fetch";
import { greeting, tk } from "@/lib/seller/format";
import { order } from "./seller-fixtures";

vi.mock("@/lib/view-transitions", () => ({ Link: (props: React.ComponentProps<"a">) => <a {...props} /> }));

const now = new Date("2026-12-01T06:00:00Z"); // noon in Dhaka

const data: Dashboard = {
  isNew: false,
  available: "Tk 4,200",
  week: salesByDay([{ placed_at: "2026-12-01T05:00:00Z", subtotal_poisha: 200_000, discount_poisha: 0 }, { placed_at: "2026-11-30T05:00:00Z", subtotal_poisha: 60_000, discount_poisha: 10_000 }], now),
  weekOrders: 2,
  returnRate: 4.5,
  newOrders: 1,
  readyForCourier: 2,
  lowStock: 3,
  returnsWaiting: 0,
  latest: [order()],
  messages: [{ id: "n1", template: "x", text: "Your shop is approved.", created_at: "2026-11-30T00:00:00Z" }],
};
const html = (d: Dashboard) => renderToString(<DashboardBody data={d} canAddProduct />).replaceAll("<!-- -->", "");

describe("dashboard figures", () => {
  it("counts the last 7 Dhaka days and leaves cancelled orders out", () => {
    const list = [
      order({ number: "A", placed_at: "2026-11-24T18:30:00Z" }), // 25 Nov in Dhaka: the first day
      order({ number: "B", placed_at: "2026-11-24T17:00:00Z" }), // 24 Nov: too old
      order({ number: "C", status: "cancelled", placed_at: "2026-12-01T01:00:00Z" }),
    ];
    expect(weekOrders(list, now).map((o) => o.number)).toEqual(["A"]);
  });

  it("adds sales by day, goods after discount, today last", () => {
    expect(data.week).toHaveLength(7);
    expect(data.week!.at(-1)).toEqual({ day: "2026-12-01", poisha: 200_000 });
    expect(data.week!.at(-2)).toEqual({ day: "2026-11-30", poisha: 50_000 });
  });

  it("works out a return rate only when there are orders", () => {
    const returns = [{ status: "approved" as const, created_at: "2026-11-30T00:00:00Z" }, { status: "rejected" as const, created_at: "2026-11-30T00:00:00Z" }];
    expect(returnRate(returns, 40, now)).toBe(2.5);
    expect(returnRate(returns, 0, now)).toBeNull();
  });

  it("writes money and the greeting", () => {
    expect(tk(125_050)).toBe("Tk 1,250.50");
    expect(tk(-125_000)).toBe("-Tk 1,250");
    expect(greeting(now)).toBe("Good afternoon");
  });

  it("follows cursors up to a ceiling", async () => {
    const load = async (c?: string) => ({ items: [c ?? "first"], next_cursor: "next" });
    expect(await readPages(load, { maxPages: 3 })).toEqual({ items: ["first", "next", "next"], next_cursor: "next" });
    expect(await mapLimit([1, 2, 3], 2, async (n) => n * 2)).toEqual([2, 4, 6]);
  });
});

describe("dashboard screen", () => {
  it("shows four tiles, bars to scale with day names, attention rows and latest orders", () => {
    const page = html(data);
    expect(page.match(/data-tile=/g)).toHaveLength(4);
    expect(page).toContain("Tk 2,500"); // the week's sales
    expect(page).toContain("2,000"); // today's bar label
    expect(page).toContain('data-bar="2026-12-01" style="height:100%"');
    expect(page).toContain('data-bar="2026-11-30" style="height:25%"');
    expect(page).toContain("Tue");
    expect(page).toContain("1 new order to confirm");
    expect(page).toContain("2 orders ready for courier");
    expect(page).toContain("3 items low or out of stock");
    expect(page).not.toContain("return request");
    expect(page).toContain('href="/seller/orders/FT-100-A"');
    expect(page).toContain("Your shop is approved.");
  });

  it("hides a tile whose number cannot be given", () => {
    const page = html({ ...data, available: null, week: null, returnRate: null });
    expect(page.match(/data-tile=/g)).toHaveLength(1);
    expect(page).not.toContain("Sales, last 7 days");
  });

  it("has a designed start for a new shop", () => {
    expect(html({ ...data, isNew: true })).toContain('href="/seller/products/new"');
  });
});

describe("seller rail", () => {
  const shop = { shop_name: "Glow Mart", status: "active", my_role: "owner", my_permissions: {} } as unknown as Shop;
  it("shows the new orders count, the current page, every route and the verified shop card", () => {
    const page = renderToString(<SellerRail shop={shop} path="/seller/orders/FT-1-A" newOrders={3} onSignOut={() => undefined} />).replaceAll("<!-- -->", "");
    expect(page).toMatch(/<a[^>]*aria-current="page"[^>]*>/);
    expect(page).toContain('3<span class="sr-only"> new</span>');
    expect(page).toContain("Glow Mart");
    expect(page).toContain("Verified");
    for (const route of ["inventory", "reviews", "questions", "shop", "kyc", "balance", "ledger", "payout-accounts", "my-plan", "team"]) expect(page).toContain(`href="/seller/${route}"`);
  });
});
