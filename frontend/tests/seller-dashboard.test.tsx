import { renderToString } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DashboardBody, loadDashboard, type Dashboard } from "@/components/seller/DashboardView";
import { SellerRail } from "@/components/seller/SellerShell";
import { SiteInfoProvider } from "@/components/site-info";
import { emptySiteInfo } from "@/lib/company";
import * as seller from "@/lib/api/seller";
import * as returnsApi from "@/lib/api/returns";
import type { Shop } from "@/lib/api/seller";
import { returnRate, salesByDay, weekOrders } from "@/lib/seller/dashboard";
import { mapLimit, readPages } from "@/lib/seller/fetch";
import { greeting, tidyMessage, tk } from "@/lib/seller/format";
import { order } from "./seller-fixtures";

vi.mock("@/lib/view-transitions", () => ({ Link: (props: React.ComponentProps<"a">) => <a {...props} /> }));

const now = new Date("2026-12-01T06:00:00Z"); // noon in Dhaka
/** The seven days of /seller/stats, as the server sends them (oldest first, today last). */
const week7 = [0, 0, 0, 0, 0, 50_000, 200_000].map((n, i) => ({ day: ["2026-11-25", "2026-11-26", "2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01"][i]!, orders: n ? 1 : 0, sales_poisha: n, sales_display: `Tk ${n / 100}` }));

const data: Dashboard = {
  isNew: false,
  available: "Tk 4,200",
  week: salesByDay(week7),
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
  it("takes the seven days from the server: today last, goods after discount", () => {
    expect(data.week).toHaveLength(7);
    expect(data.week!.at(-1)).toEqual({ day: "2026-12-01", poisha: 200_000 });
    expect(data.week!.at(-2)).toEqual({ day: "2026-11-30", poisha: 50_000 });
    expect(weekOrders(week7)).toBe(2);
  });

  it("hides the chart for a member who may not see money", () => {
    expect(salesByDay(week7.map((d) => ({ ...d, sales_poisha: null, sales_display: null })))).toBeNull();
    expect(salesByDay([])).toBeNull();
  });

  it("works out a return rate only when there are orders", () => {
    expect(returnRate(1, 40)).toBe(2.5);
    expect(returnRate(2, 18)).toBe(11.1);
    expect(returnRate(1, 0)).toBeNull();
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
    for (const route of ["inventory", "reviews", "questions", "shop", "kyc", "balance", "ledger", "payout-accounts", "team"]) expect(page).toContain(`href="/seller/${route}"`);
    // plans are off at launch: nothing to choose, so no link
    expect(page).not.toContain('href="/seller/my-plan"');
  });

  it("links the plan page when the server says plans are on", () => {
    const page = renderToString(
      <SiteInfoProvider value={{ ...emptySiteInfo("example.test"), plans_enabled: true }}>
        <SellerRail shop={shop} path="/seller" newOrders={0} onSignOut={() => undefined} />
      </SiteInfoProvider>,
    );
    expect(page).toContain('href="/seller/my-plan"');
  });
});

describe("dashboard messages (found with the real API: all of them were listed, as raw text messages)", () => {
  it("writes a text message as a plain line without sender or web address", () => {
    expect(tidyMessage("Freya Trading: new order FT-1-A, Tk 610 cash on delivery. Confirm it at https://freyatradingbd.com/seller/orders")).toBe("New order FT-1-A, Tk 610 cash on delivery.");
    expect(tidyMessage("Freya Trading: return RT-7 for order FT-1-A. Approve or reject it within 48 hours: https://x.test/seller/returns")).toBe("Return RT-7 for order FT-1-A. Approve or reject it within 48 hours.");
    expect(tidyMessage("Freya Trading: your payout of Tk 6,606 was sent. Reference BKASH-1.")).toBe("Your payout of Tk 6,606 was sent. Reference BKASH-1.");
  });

  it("lists only the newest five", () => {
    const many = Array.from({ length: 9 }, (_, i) => ({ id: `n${i}`, template: "x", text: `Freya Trading: message number ${i}.`, created_at: "2026-11-30T00:00:00Z" }));
    const page = html({ ...data, messages: many });
    expect(page).toContain("Message number 4.");
    expect(page).not.toContain("Message number 5.");
    expect(page).not.toContain("Freya Trading: message");
  });
});

describe("loading the dashboard (gaps filled by the API: no reading of every order, return or page)", () => {
  const shopOf = (permissions: Record<string, boolean>, role = "staff") => ({ shop_name: "Glow Mart", status: "active", my_role: role, my_permissions: permissions }) as unknown as Shop;
  const stats = { today: { orders: 1, sales_poisha: 200_000, sales_display: "Tk 2,000", average_order_poisha: 0, average_order_display: "" }, last_30_days: { orders: 18, sales_poisha: 0, sales_display: "", average_order_poisha: 0, average_order_display: "" }, last_7_days: week7, pending_to_confirm: 4, low_stock_count: 3 };

  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(seller, "fetchSellerStats").mockResolvedValue(stats as never);
    vi.spyOn(seller, "fetchBalance").mockResolvedValue({ available_display: "Tk 7,209" } as never);
    vi.spyOn(seller, "listSellerOrders").mockResolvedValue({ items: [order(), order({ number: "FT-101-A" })], next_cursor: null } as never);
    vi.spyOn(seller, "listProducts").mockResolvedValue({ items: [{ id: "p" }], next_cursor: null } as never);
    vi.spyOn(seller, "fetchSellerNotifications").mockResolvedValue([] as never);
    vi.spyOn(returnsApi, "fetchReturnSummary").mockResolvedValue({ waiting_for_decision: 1, last_30_days: 2 });
  });

  it("makes every number from the stats, the balance and the return summary", async () => {
    const d = await loadDashboard(shopOf({}, "owner"));
    expect(d.week!.at(-1)!.poisha).toBe(200_000);
    expect(d.weekOrders).toBe(2);
    expect(d.returnRate).toBe(11.1);
    expect(d.returnsWaiting).toBe(1);
    expect(d.newOrders).toBe(4);
    expect(d.lowStock).toBe(3);
    expect(d.available).toBe("Tk 7,209");
    expect(d.latest).toHaveLength(2);
    // one read of the stats, one of the orders for the list, none for each order or return
    expect(seller.fetchSellerStats).toHaveBeenCalledTimes(1);
    expect(seller.listSellerOrders).toHaveBeenCalledWith({ limit: 4 });
    expect(seller.listSellerOrders).toHaveBeenCalledWith({ statuses: ["packed"] });
  });

  it("asks only for what the member may see", async () => {
    const d = await loadDashboard(shopOf({ orders: true }));
    expect(seller.fetchBalance).not.toHaveBeenCalled();
    expect(seller.listProducts).not.toHaveBeenCalled();
    expect(d.available).toBeNull();
    expect(d.lowStock).toBeNull();
    expect(d.week).toBeNull(); // no money permission: no chart
    expect(d.weekOrders).toBe(2);
  });

  it("recognises a new shop", async () => {
    vi.spyOn(seller, "fetchSellerStats").mockResolvedValue({ ...stats, last_30_days: { ...stats.last_30_days, orders: 0 } } as never);
    vi.spyOn(seller, "listSellerOrders").mockResolvedValue({ items: [], next_cursor: null } as never);
    vi.spyOn(seller, "listProducts").mockResolvedValue({ items: [], next_cursor: null } as never);
    expect((await loadDashboard(shopOf({}, "owner"))).isNew).toBe(true);
  });
});
