import { renderToString } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { OrderDrawerBody, packingSlip, type OrderActions } from "@/components/seller/OrderDrawer";
import { OrdersBody } from "@/components/seller/OrderViews";
import { ORDER_FILTERS, progress, shownPhone } from "@/lib/seller/orders";
import { api } from "@/lib/api/client";
import { listSellerOrders, type SellerOrderDetail } from "@/lib/api/seller";
import { order, orderDetail } from "./seller-fixtures";

const none = () => undefined;
const actions: OrderActions = { confirm: none, pack: none, cancel: none, book: none, slip: none, label: none, copy: none };
const shippedWith = (shipment: Partial<NonNullable<SellerOrderDetail["shipment"]>>) => orderDetail({ status: "handed_to_courier", actions: [], courier_name: "steadfast", tracking_code: "SF-9", shipment: { courier: "steadfast", status: "booked", consignment_id: "C1", tracking_code: "SF-9", cod_amount_poisha: 0, cod_amount_display: "Tk 0", delivery_charge_poisha: 0, weight_grams: 300, error: null, booked_at: null, picked_at: null, delivered_at: null, has_label: true, tracking_url: null, ...shipment } });
const clean = (page: string) => page.replaceAll("<!-- -->", "");
const drawer = (o: SellerOrderDetail, failure: string | null = null) => clean(renderToString(<OrderDrawerBody order={o} busy={null} failure={failure} actions={actions} />));

const list = [
  order(),
  order({ number: "FT-101-A", status: "packed", customer_name: "Karim Uddin" }),
  order({ number: "FT-102-A", status: "out_for_delivery", paid_online: true }),
];

describe("orders list", () => {
  it("asks the server for the pill's statuses and the words (the screen no longer filters what it has loaded)", async () => {
    const get = vi.spyOn(api, "GET").mockResolvedValue({ data: { items: [], next_cursor: null }, error: undefined, response: new Response() } as never);
    await listSellerOrders({ statuses: ORDER_FILTERS["To pack"], q: "karim", limit: 50 });
    expect(get).toHaveBeenLastCalledWith("/api/v1/seller/orders", { params: { query: { status: ["confirmed", "packed"], q: "karim", cursor: undefined, limit: 50 } } });
    await listSellerOrders();
    expect(get).toHaveBeenLastCalledWith("/api/v1/seller/orders", { params: { query: { status: undefined, q: undefined, cursor: undefined, limit: 20 } } });
    get.mockRestore();
  });

  it("has the four groups of the design, and All asks for none", () => {
    expect(ORDER_FILTERS).toEqual({ All: null, New: ["pending"], "To pack": ["confirmed", "packed"], Shipped: ["handed_to_courier", "out_for_delivery"], Delivered: ["delivered"] });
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
    // the server already filtered: an empty answer to a filter or a search is "no match"
    expect(renderToString(<OrdersBody orders={[]} filter="Delivered" search="" onFilter={none} onSearch={none} onOpen={none} />)).toContain("No orders match");
    expect(renderToString(<OrdersBody orders={[]} filter="All" search="zzz" onFilter={none} onSearch={none} onOpen={none} />)).toContain("No orders match");
  });
});

describe("order drawer", () => {
  it("masks the phone except while the parcel is handed to the courier", () => {
    expect(shownPhone("01712345678", "pending")).toBe("017••••••78");
    // the API sends +880…: the mask follows the same shape, and a number the server hid is left as it came
    expect(shownPhone("+8801711000011", "pending")).toBe("017••••••11");
    expect(shownPhone("+88017•••••678", "confirmed")).toBe("+88017•••••678");
    expect(shownPhone("+8801711000011", "packed")).toBe("01711000011");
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

  it("shows the customer's total, and the other products of the parcel", () => {
    const page = clean(renderToString(<OrdersBody orders={[order({ item_lines: 3, item_count: 5, total_display: "Tk 3,060", paid_online: true, cod_amount_display: "Tk 0" })]} filter="All" search="" onFilter={none} onSearch={none} onOpen={none} />));
    expect(page).toContain("Tk 3,060"); // a prepaid order shows what it came to, not only "Paid online"
    expect(page).toContain("Paid online");
    expect(page).toContain("and 2 more");
    expect(page).toContain("Qty 5 in this order");
    expect(clean(renderToString(<OrdersBody orders={[order()]} filter="All" search="" onFilter={none} onSearch={none} onOpen={none} />))).not.toContain(" more");
  });

  it("Shipped: copies the tracking link when the courier has a page for it, else only a code the API returned", () => {
    const withLink = drawer(shippedWith({ tracking_url: "https://steadfast.com.bd/t/SF-9" }));
    expect(withLink).toContain("Copy tracking link");
    expect(withLink).not.toContain("Copy tracking code");
    expect(withLink).toContain('href="https://steadfast.com.bd/t/SF-9"');
    expect(withLink).toContain("Tracking code SF-9");
    const codeOnly = drawer(shippedWith({ tracking_url: null }));
    expect(codeOnly).toContain("Copy tracking code");
    expect(codeOnly).not.toContain("Copy tracking link");
    expect(codeOnly).not.toContain("Open the tracking page");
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

  it("offers the courier label beside the packing slip only when the courier has made one", () => {
    expect(drawer(shippedWith({ has_label: true }))).toContain("Courier label");
    expect(drawer(shippedWith({ has_label: false }))).not.toContain("Courier label");
    expect(drawer(orderDetail())).not.toContain("Courier label");
  });

  it("asks the server for the packing slip, and prints in the browser only when it has no PDF engine", async () => {
    const print = vi.fn();
    const answer = (code: string, status: number) => ({ data: undefined, error: { error: { code, message: "No." } }, response: new Response(null, { status }) }) as never;
    const get = vi.spyOn(api, "GET").mockResolvedValue(answer("pdf_unavailable", 503));
    await packingSlip("FT-100-A", print);
    expect(get).toHaveBeenLastCalledWith("/api/v1/seller/orders/{number}/packing-slip", { params: { path: { number: "FT-100-A" } }, parseAs: "blob" });
    expect(print).toHaveBeenCalledOnce();
    get.mockResolvedValue(answer("order_not_found", 404));
    await expect(packingSlip("FT-100-A", print)).rejects.toThrow("No.");
    expect(print).toHaveBeenCalledOnce();
    get.mockRestore();
  });

  it("shows a failure inside the drawer and hides money access it was not given", () => {
    expect(drawer(orderDetail(), "The order was already cancelled")).toMatch(/role="alert"[^>]*>.*already cancelled/);
    expect(drawer(orderDetail({ commission_poisha: null, earnings_poisha: null }))).not.toContain("You receive");
  });
});
