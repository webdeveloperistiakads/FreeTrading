import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { OrderDrawerBody, type OrderActions } from "@/components/seller/OrderDrawer";
import { OrdersBody } from "@/components/seller/OrderViews";
import { findOrders, progress, shownPhone } from "@/lib/seller/orders";
import type { SellerOrderDetail } from "@/lib/api/seller";
import { order, orderDetail } from "./seller-fixtures";

const none = () => undefined;
const actions: OrderActions = { confirm: none, pack: none, cancel: none, book: none, slip: none, copy: none };
const clean = (page: string) => page.replaceAll("<!-- -->", "");
const drawer = (o: SellerOrderDetail, failure: string | null = null) => clean(renderToString(<OrderDrawerBody order={o} busy={null} failure={failure} actions={actions} />));

const list = [
  order(),
  order({ number: "FT-101-A", status: "packed", customer_name: "Karim Uddin" }),
  order({ number: "FT-102-A", status: "out_for_delivery", paid_online: true }),
];

describe("orders list", () => {
  it("filters by pill and searches number or customer", () => {
    expect(findOrders(list, "To pack", "").map((o) => o.number)).toEqual(["FT-101-A"]);
    expect(findOrders(list, "Shipped", "").map((o) => o.number)).toEqual(["FT-102-A"]);
    expect(findOrders(list, "All", "karim").map((o) => o.number)).toEqual(["FT-101-A"]);
    expect(findOrders(list, "All", "102").map((o) => o.number)).toEqual(["FT-102-A"]);
  });

  it("shows pills, search and a labelled table", () => {
    const page = clean(renderToString(<OrdersBody orders={list} filter="All" search="" onFilter={none} onSearch={none} onOpen={none} />));
    for (const pill of ["All", "New", "To pack", "Shipped", "Delivered"]) expect(page).toContain(`>${pill}</button>`);
    expect(page).toContain('aria-label="Search orders"');
    expect(page.match(/<th scope="col"/g)).toHaveLength(6);
    expect(page).toContain('data-label="Placed"');
    expect(page).toContain("Tk 1,310");
    expect(page).toContain("Paid online");
    expect(page).toContain("Dhanmondi, Dhaka");
  });

  it("says when there is nothing, or nothing matches", () => {
    expect(renderToString(<OrdersBody orders={[]} filter="All" search="" onFilter={none} onSearch={none} onOpen={none} />)).toContain("No orders yet");
    expect(renderToString(<OrdersBody orders={list} filter="Delivered" search="" onFilter={none} onSearch={none} onOpen={none} />)).toContain("No orders match");
  });
});

describe("order drawer", () => {
  it("masks the phone except while the parcel is handed to the courier", () => {
    expect(shownPhone("01712345678", "pending")).toBe("017••••••78");
    expect(drawer(orderDetail())).not.toContain("01712345678");
    expect(drawer(orderDetail({ status: "packed", actions: ["book_courier", "cancel"] }))).toContain("01712345678");
  });

  it("marks the progress steps from the status and history", () => {
    const steps = progress(orderDetail({ status: "handed_to_courier", timeline: [{ status: "packed", label: "Packed", at: "2026-12-01T05:00:00Z", note: null }] }));
    expect(steps.map((s) => [s.label, s.done])).toEqual([["Order placed", true], ["Packed and ready", true], ["Handed to courier", true], ["Delivered", false]]);
  });

  it("New: confirm or cannot fulfil, the money and a packing slip", () => {
    const page = drawer(orderDetail());
    expect(page).toContain("Confirm order");
    expect(page).toContain("Cannot fulfil");
    expect(page).toContain("Packing slip");
    expect(page).toContain("Customer pays on delivery");
    expect(page).toContain("Tk 1,310");
    expect(page).toContain("You receive after commission");
    expect(page).toContain("Tk 1,125");
    expect(page).not.toContain("Tracking code");
  });

  it("To pack: pack first, then book the courier pickup", () => {
    expect(drawer(orderDetail({ status: "confirmed", actions: ["pack", "cancel"] }))).toContain("Mark as packed");
    expect(drawer(orderDetail({ status: "packed", actions: ["book_courier", "cancel"] }))).toContain("Book courier pickup");
  });

  it("Shipped: copies only a tracking code the API returned", () => {
    const shipped = orderDetail({ status: "handed_to_courier", actions: [], courier_name: "pathao", tracking_code: "PX-9" });
    expect(drawer(shipped)).toContain("Copy tracking code");
    expect(drawer(shipped)).toContain("Pathao");
    const without = drawer({ ...shipped, tracking_code: null, courier_name: null });
    expect(without).not.toContain("Copy tracking code");
    expect(without).not.toContain("Pathao");
    expect(without).toContain("has not given a tracking code");
  });

  it("shows a failure inside the drawer and hides money access it was not given", () => {
    expect(drawer(orderDetail(), "The order was already cancelled")).toMatch(/role="alert"[^>]*>.*already cancelled/);
    expect(drawer(orderDetail({ commission_poisha: null, earnings_poisha: null }))).not.toContain("You receive");
  });
});
