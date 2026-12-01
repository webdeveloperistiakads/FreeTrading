"use client";

import { useCallback } from "react";
import { ArrowRight, ArrowUUpLeft, CheckCircle, Package, Tray, Truck, type Icon } from "@phosphor-icons/react";
import { fetchBalance, fetchSellerNotifications, fetchSellerOrder, fetchSellerStats, listProducts, listSellerOrders, type SellerNotification, type SellerOrderRow, type Shop } from "@/lib/api/seller";
import { fetchShopReturns } from "@/lib/api/returns";
import { useFirstName } from "@/lib/auth/useFirstName";
import { Link } from "@/lib/view-transitions";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/primitives";
import { formatDate, formatDateTime } from "@/lib/format";
import { olderThan, returnRate, salesByDay, weekOrders, WEEK_DETAIL_LIMIT, type DaySales } from "@/lib/seller/dashboard";
import { mapLimit, readPages } from "@/lib/seller/fetch";
import { dayName, greeting, tk } from "@/lib/seller/format";
import { ORDER_PILL } from "@/lib/seller/orders";
import { allowed, useShop } from "./SellerShell";
import { Card, PageHead, useLoad } from "./parts";
import { ErrorState, Loading, Pill, Thumb, Tile } from "./ui";

/** Everything the dashboard shows. `null` means the number cannot be given (no permission, or the API cannot say). */
export interface Dashboard {
  isNew: boolean;
  available: string | null;
  week: DaySales[] | null;
  weekOrders: number | null;
  returnRate: number | null;
  newOrders: number | null;
  readyForCourier: number | null;
  lowStock: number | null;
  returnsWaiting: number | null;
  latest: SellerOrderRow[] | null;
  /** What Freya told the shop, newest first. */
  messages: SellerNotification[];
}

/** Reads the existing Seller Center calls this member may use. */
export async function loadDashboard(shop: Shop, now = new Date()): Promise<Dashboard> {
  const orders = allowed(shop, "orders");
  const money = allowed(shop, "money");
  const products = allowed(shop, "products");
  const before7 = olderThan(7, now);
  const before30 = olderThan(30, now);

  const [stats, balance, recent, packed, returns, waiting, firstProducts, messages] = await Promise.all([

    fetchSellerStats(),
    money ? fetchBalance() : null,
    orders ? readPages((c) => listSellerOrders(undefined, c), { maxPages: 15, enough: (page) => page.some((o) => before7(o.placed_at)) }) : null,
    orders ? readPages((c) => listSellerOrders("packed", c)) : null,
    orders ? readPages((c) => fetchShopReturns(undefined, c), { maxPages: 15, enough: (page) => page.some((r) => before30(r.created_at)) }) : null,
    orders ? readPages((c) => fetchShopReturns("requested", c)) : null,
    products ? listProducts() : null,
    fetchSellerNotifications(),
  ]);

  // A list is complete for a span when it ended, or reached something older than the span.
  const weekRead = recent !== null && (!recent.next_cursor || recent.items.some((o) => before7(o.placed_at)));
  const thisWeek = weekRead ? weekOrders(recent.items, now) : null;
  const week = money && thisWeek && thisWeek.length <= WEEK_DETAIL_LIMIT ? salesByDay(await mapLimit(thisWeek, 5, (o) => fetchSellerOrder(o.number)), now) : null;
  const returnsRead = returns !== null && (!returns.next_cursor || returns.items.some((r) => before30(r.created_at)));

  return {
    isNew: (firstProducts === null || firstProducts.items.length === 0) && (recent === null || recent.items.length === 0) && stats.last_30_days.orders === 0,
    available: balance?.available_display ?? null,
    week,
    weekOrders: thisWeek?.length ?? null,
    returnRate: returnsRead ? returnRate(returns.items, stats.last_30_days.orders, now) : null,
    newOrders: orders ? stats.pending_to_confirm : null,
    readyForCourier: packed && !packed.next_cursor ? packed.items.length : null,
    lowStock: products ? stats.low_stock_count : null,
    returnsWaiting: waiting && !waiting.next_cursor ? waiting.items.length : null,
    latest: recent ? recent.items.slice(0, 4) : null,
    messages,
  };
}

export function SalesChart({ week }: { week: DaySales[] }) {
  const most = Math.max(...week.map((d) => d.poisha));
  return (
    <Card title="Sales, last 7 days">
      <ol className="sc-bars">
        {week.map((d) => (
          <li key={d.day} className="min-w-0 text-center">
            <div className="sc-plot" aria-hidden="true">
              <div className="sc-bar" data-bar={d.day} style={{ height: most ? `${(d.poisha / most) * 100}%` : "0%" }} />
            </div>
            <p className="mt-1.5 text-xs font-semibold"><abbr title={dayName(d.day, "long")} className="no-underline">{dayName(d.day)}</abbr></p>
            <p className="whitespace-nowrap text-[0.6875rem] text-muted"><span className="max-sm:sr-only">Tk </span>{tk(d.poisha).replace("Tk ", "")}</p>
          </li>
        ))}
      </ol>
      {most === 0 && <p className="text-sm text-muted">No sales in these 7 days.</p>}
    </Card>
  );
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function Attention({ data }: { data: Dashboard }) {
  const rows: { count: number | null; text: (n: number) => string; href: string; icon: Icon }[] = [
    { count: data.newOrders, text: (n) => `${plural(n, "new order", "new orders")} to confirm`, href: "/seller/orders?filter=New", icon: Tray },
    { count: data.readyForCourier, text: (n) => `${plural(n, "order", "orders")} ready for courier`, href: "/seller/orders?filter=To+pack", icon: Truck },
    { count: data.lowStock, text: (n) => `${plural(n, "item", "items")} low or out of stock`, href: "/seller/inventory", icon: Package },
    { count: data.returnsWaiting, text: (n) => `${plural(n, "return request", "return requests")} waiting`, href: "/seller/returns", icon: ArrowUUpLeft },
  ];
  const open = rows.filter((r) => (r.count ?? 0) > 0);
  return (
    <Card title="Needs your attention">
      {open.length === 0 ? (
        <p className="flex items-center gap-2 text-sm text-muted"><CheckCircle size="1.25rem" weight="fill" className="text-success" aria-hidden="true" />Nothing is waiting for you.</p>
      ) : (
        <ul className="divide-y divide-line">
          {open.map((r) => (
            <li key={r.href}>
              <Link href={r.href} className="flex min-h-12 items-center gap-3 rounded-lg px-1 text-sm font-semibold hover:bg-page">
                <r.icon size="1.25rem" weight="duotone" className="shrink-0 text-brand" aria-hidden="true" />
                <span className="min-w-0 flex-1">{r.text(r.count!)}</span>
                <ArrowRight size="1rem" className="shrink-0 text-muted" aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function Messages({ list }: { list: SellerNotification[] }) {
  if (list.length === 0) return null;
  return (
    <Card title="Messages">
      <ul className="divide-y divide-line">
        {list.map((n) => (
          <li key={n.id} className="flex flex-wrap justify-between gap-2 py-2.5 text-sm"><span className="min-w-0 flex-1">{n.text}</span><span className="text-xs text-muted">{formatDate(n.created_at)}</span></li>
        ))}
      </ul>
    </Card>
  );
}

export function DashboardBody({ data, canAddProduct }: { data: Dashboard; canAddProduct: boolean }) {
  if (data.isNew) {
    return (
      <>
        <EmptyState
          title="Add your first product"
          body="Your shop is empty. Add a product and send it for review. Your orders and sales will show here."
          action={canAddProduct ? <ButtonLink href="/seller/products/new">Add your first product</ButtonLink> : undefined}
        />
        <Messages list={data.messages} />
      </>
    );
  }
  const sales = data.week?.reduce((sum, d) => sum + d.poisha, 0);
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {data.available !== null && <Tile name="available" dark label="Available to pay out" value={data.available} />}
        {sales !== undefined && <Tile name="sales" label="Sales this week" value={tk(sales)} note="Last 7 days, goods after discount" />}
        {data.weekOrders !== null && <Tile name="orders" label="Orders this week" value={data.weekOrders} note="Last 7 days, cancelled left out" />}
        {data.returnRate !== null && <Tile name="return-rate" label="Return rate" value={`${data.returnRate}%`} note="Return requests per order, last 30 days" />}
      </div>
      <div className={data.week ? "grid items-start gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]" : "grid gap-4"}>
        {data.week && <SalesChart week={data.week} />}
        <Attention data={data} />
      </div>
      {data.latest && (
        <Card title="Latest orders">
          {data.latest.length === 0 ? <p className="text-sm text-muted">No orders yet.</p> : (
            <ul className="divide-y divide-line">
              {data.latest.map((o) => (
                <li key={o.number}>
                  <Link href={`/seller/orders/${o.number}`} className="flex min-h-16 items-center gap-3 rounded-lg px-1 py-2 hover:bg-page">
                    <Thumb url={o.first_item_image_url} />
                    <span className="min-w-0 flex-1">
                      <span className="block break-words text-sm font-semibold">{o.number}</span>
                      <span className="block text-xs text-muted">{o.customer_name} · {formatDateTime(o.placed_at)}</span>
                    </span>
                    <span className="flex shrink-0 flex-col items-end gap-1 sm:flex-row sm:items-center sm:gap-3">
                      <Pill pill={ORDER_PILL[o.status]} />
                      <b className="text-sm">{o.paid_online ? "Paid online" : o.cod_amount_display}</b>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}
      <Messages list={data.messages} />
    </>
  );
}

export function DashboardView() {
  const { shop } = useShop();
  const first = useFirstName();
  const load = useCallback(() => loadDashboard(shop), [shop]);
  const { data, error, reload } = useLoad(load);
  const canAdd = allowed(shop, "products");
  return (
    <>
      <PageHead title="Dashboard" text={`${greeting(new Date())}, ${first}. Here is how ${shop.shop_name} is doing.`} action={canAdd ? <ButtonLink href="/seller/products/new">Add a product</ButtonLink> : undefined} />
      {data ? <DashboardBody data={data} canAddProduct={canAdd} /> : error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Loading tiles={4} />}
    </>
  );
}
