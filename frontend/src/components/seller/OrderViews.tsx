"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { MagnifyingGlass } from "@phosphor-icons/react";
import { fetchSellerOrder, listSellerOrders, type SellerOrderRow } from "@/lib/api/seller";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/primitives";
import { TextInput } from "@/components/forms";
import { formatDateTime } from "@/lib/format";
import { ORDER_FILTERS, ORDER_PILL, type OrderFilter } from "@/lib/seller/orders";
import { useShop } from "./SellerShell";
import { PageHead, useAction, useLoad } from "./parts";
import { OrderDrawer } from "./OrderDrawer";
import { ErrorState, FilterPills, Loading, Pill, Thumb } from "./ui";

/** How many orders one read brings. The filter and the words are the server's work. */
const PAGE = 50;
const SEARCH_DELAY_MS = 300;

export function OrdersTable({ orders, onOpen }: { orders: SellerOrderRow[]; onOpen: (number: string) => void }) {
  return (
    <div className="sc-table-box">
      <table className="sc-table">
        <thead>
          <tr>
            <th scope="col">Order</th>
            <th scope="col">Customer</th>
            <th scope="col">Item and quantity</th>
            <th scope="col" className="sc-num">Total</th>
            <th scope="col">Status</th>
            <th scope="col">Placed</th>
          </tr>
        </thead>
        <tbody>
          {orders.map((o) => (
            <tr key={o.number} data-click data-row={o.number} onClick={() => onOpen(o.number)}>
              <td data-main data-label="Order">
                {/* a real link: it opens in a new tab too. A plain click opens the drawer through the row. */}
                <a href={`/seller/orders/${o.number}`} className="sc-open" onClick={(e) => { if (e.metaKey || e.ctrlKey || e.shiftKey) e.stopPropagation(); else e.preventDefault(); }}>{o.number}</a>
              </td>
              <td data-label="Customer">
                <span>{o.customer_name}<span className="block text-xs text-muted">{o.area}, {o.district}</span></span>
              </td>
              <td data-label="Item">
                <span className="flex min-w-0 items-center gap-3">
                  <Thumb url={o.first_item_image_url} className="size-10" />
                  <span className="min-w-0"><span className="line-clamp-2">{o.first_item_name}{o.item_lines > 1 && <span className="text-muted"> and {o.item_lines - 1} more</span>}</span><span className="block text-xs text-muted">Qty {o.item_count}{o.item_count > 1 ? " in this order" : ""}</span></span>
                </span>
              </td>
              <td data-label="Total" className="sc-num font-bold">{o.total_display}{o.paid_online && <span className="block text-xs font-normal text-muted">Paid online</span>}</td>
              <td data-label="Status"><Pill pill={ORDER_PILL[o.status]} /></td>
              <td data-label="Placed" className="whitespace-nowrap">{formatDateTime(o.placed_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** `orders` are the ones the server found for this filter and these words. */
export function OrdersBody({ orders, filter, search, onFilter, onSearch, onOpen }: { orders: SellerOrderRow[]; filter: OrderFilter; search: string; onFilter: (f: OrderFilter) => void; onSearch: (s: string) => void; onOpen: (number: string) => void }) {
  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <FilterPills label="Filter orders" options={Object.keys(ORDER_FILTERS) as OrderFilter[]} value={filter} onChange={onFilter} />
        <div className="w-full sm:w-[24rem]">
          <TextInput type="search" icon={MagnifyingGlass} aria-label="Search orders" placeholder="Order number or customer" value={search} onChange={(e) => onSearch(e.target.value)} />
        </div>
      </div>
      {orders.length > 0 ? (
        <OrdersTable orders={orders} onOpen={onOpen} />
      ) : filter === "All" && !search.trim() ? (
        <EmptyState title="No orders yet" body="New orders appear here as customers place them." />
      ) : (
        <EmptyState title="No orders match" body="Try another filter or search." />
      )}
    </>
  );
}

const filterFromAddress = (): OrderFilter => {
  const asked = typeof window === "undefined" ? null : new URLSearchParams(window.location.search).get("filter");
  return asked && asked in ORDER_FILTERS ? (asked as OrderFilter) : "All";
};

export function SellerOrdersView({ openNumber }: { openNumber?: string }) {
  const router = useRouter();
  const { refreshCounts } = useShop();
  const { busy, run } = useAction();
  const [filter, setFilter] = useState<OrderFilter>("All");
  const [search, setSearch] = useState("");
  /** The words once typing has paused: one read for the whole word, not one for each letter. */
  const [words, setWords] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setWords(search.trim()), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [search]);
  const asked = useCallback(() => listSellerOrders({ statuses: ORDER_FILTERS[filter] ?? undefined, q: words, limit: PAGE }), [filter, words]);
  const { data, setData, reload, error } = useLoad(asked);
  const [open, setOpen] = useState<string | null>(openNumber ?? null);
  useEffect(() => setFilter(filterFromAddress()), []);

  const changed = useCallback(() => {
    refreshCounts();
    void reload();
  }, [refreshCounts, reload]);
  const close = () => {
    setOpen(null);
    if (openNumber) router.replace("/seller/orders");
  };

  return (
    <>
      <PageHead title="Orders" text="Confirm new orders, pack them and hand them to a courier." action={<Button variant="outline" loading={busy === "refresh"} onClick={() => void run("refresh", async () => { await reload(); refreshCounts(); })}>Refresh</Button>} />
      {data ? (
        <>
          {error && <p role="alert" className="text-sm text-danger">The list could not be refreshed: {error}</p>}
          <OrdersBody orders={data.items} filter={filter} search={search} onFilter={setFilter} onSearch={setSearch} onOpen={setOpen} />
          {data.next_cursor && (
            <div className="space-y-2">
              <p className="text-sm text-muted">Showing the {data.items.length} newest orders.</p>
              <Button variant="outline" loading={busy === "more"} onClick={() => void run("more", async () => {
                const more = await listSellerOrders({ statuses: ORDER_FILTERS[filter] ?? undefined, q: words, cursor: data.next_cursor!, limit: PAGE });
                setData({ items: [...data.items, ...more.items], next_cursor: more.next_cursor ?? null });
              })}>Load older orders</Button>
            </div>
          )}
        </>
      ) : error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Loading />}
      <OrderDrawer number={open} load={fetchSellerOrder} onClose={close} onChanged={changed} />
    </>
  );
}
