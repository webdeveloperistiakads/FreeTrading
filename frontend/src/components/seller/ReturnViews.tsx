"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Info } from "@phosphor-icons/react";
import { approveShopReturn, bookReturnPickup, fetchShopReturn, fetchShopReturns, REASONS, receiveShopReturn, rejectShopReturn, type Return, type ReturnDetail, type ReturnStatus } from "@/lib/api/returns";
import { fetchSellerOrder } from "@/lib/api/seller";
import { ReturnPanel, RETURN_STATUS } from "@/components/returns/ReturnPanel";
import { usePages } from "@/components/admin/kit";
import { EmptyState } from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/format";
import { mapLimit } from "@/lib/seller/fetch";
import type { Tone } from "@/lib/seller/orders";
import { useShop } from "./SellerShell";
import { PageHead, useLoad } from "./parts";
import { ErrorState, FilterPills, Loading, Pill, SideDrawer } from "./ui";

const TABS: Record<string, ReturnStatus | undefined> = {
  All: undefined,
  "To decide": "requested",
  Approved: "approved",
  "Pickup booked": "pickup_booked",
  Refunded: "refunded",
};

const TONE: Record<ReturnStatus, Tone> = { requested: "warning", approved: "brand", rejected: "danger", pickup_booked: "brand", received: "brand", refunded: "success", closed: "success" };

export function ReturnsTable({ returns, customers, onOpen }: { returns: Return[]; customers: Record<string, string>; onOpen: (number: string) => void }) {
  return (
    <div className="sc-table-box">
      <table className="sc-table">
        <thead><tr><th scope="col">Request</th><th scope="col">Customer</th><th scope="col">Product</th><th scope="col">Reason</th><th scope="col">Status</th></tr></thead>
        <tbody>
          {returns.map((r) => (
            <tr key={r.number} data-click data-row={r.number} onClick={() => onOpen(r.number)}>
              <td data-main data-label="Request">
                <span>
                  <a href={`/seller/returns/${r.number}`} className="sc-open" onClick={(e) => { if (e.metaKey || e.ctrlKey || e.shiftKey) e.stopPropagation(); else e.preventDefault(); }}>
                    {r.number}
                    <span className="text-xs font-normal text-muted">Order {r.seller_order_number}</span>
                  </a>
                </span>
              </td>
              <td data-label="Customer">{customers[r.seller_order_number] ?? "…"}</td>
              <td data-label="Product">{r.items.map((i) => `${i.name} × ${i.qty}`).join(", ")}</td>
              <td data-label="Reason">{REASONS[r.reason]}</td>
              <td data-label="Status">
                <span>
                  <Pill pill={[RETURN_STATUS[r.status], TONE[r.status]]} />
                  {r.status === "requested" && <span className="mt-0.5 block text-xs text-muted">Decide by {formatDateTime(r.seller_deadline)}</span>}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ApprovalCard() {
  return (
    <aside aria-label="When a return is approved" className="rounded-card border border-line bg-surface p-5">
      <h2 className="flex items-center gap-2 text-[1.125rem]"><Info size="1.25rem" weight="duotone" className="text-brand" aria-hidden="true" />When a return is approved</h2>
      <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-sm">
        <li>The item is picked up from the customer.</li>
        <li>When it is back with you, mark it received. It goes back into stock.</li>
        <li>For a refund, the money returned to the customer is taken from your balance, and the commission on it is given back.</li>
      </ol>
      <p className="mt-3 text-sm text-muted">Approve or reject within 48 hours. After that Freya decides.</p>
    </aside>
  );
}

/** One request beside the list. The buttons are the ones the server allows. */
function ReturnDrawer({ number, onClose, onChanged }: { number: string; onClose: () => void; onChanged: () => void }) {
  const load = useCallback(() => fetchShopReturn(number), [number]);
  const { data, error, reload } = useLoad<ReturnDetail>(load);
  return (
    <SideDrawer open onClose={onClose} title={`Return ${number}`}>
      {data ? (
        <>
          {error && <p role="alert" className="mb-3 text-sm text-danger">{error}</p>}
          <ReturnPanel data={data} onChange={async () => { await reload(); onChanged(); }} actions={{ approve: approveShopReturn, reject: rejectShopReturn, receive: receiveShopReturn, bookPickup: bookReturnPickup }} />
        </>
      ) : error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Loading rows={3} />}
    </SideDrawer>
  );
}

/** The list does not carry the customer's name: it is read from the order each request belongs to. */
function useCustomers(returns: Return[] | null) {
  const [names, setNames] = useState<Record<string, string>>({});
  const asked = useRef(new Set<string>());
  const wanted = (returns ?? []).map((r) => r.seller_order_number).join(",");
  useEffect(() => {
    const numbers = [...new Set(wanted.split(","))].filter((n) => n && !asked.current.has(n));
    numbers.forEach((n) => asked.current.add(n));
    void mapLimit(numbers, 4, async (n) => {
      const name = await fetchSellerOrder(n).then((o) => o.address.name, () => "–");
      setNames((all) => ({ ...all, [n]: name }));
    });
  }, [wanted]);
  return names;
}

export function SellerReturnsView({ openNumber }: { openNumber?: string }) {
  const router = useRouter();
  const { refreshCounts } = useShop();
  const [tab, setTab] = useState("All");
  const load = useCallback((cursor?: string) => fetchShopReturns(TABS[tab], cursor), [tab]);
  const { items, placeholder, moreButton, reload } = usePages(load);
  const customers = useCustomers(placeholder ? null : items);
  const [open, setOpen] = useState<string | null>(openNumber ?? null);
  const close = () => {
    setOpen(null);
    if (openNumber) router.replace("/seller/returns");
  };
  return (
    <>
      <PageHead title="Returns" text="Requests from customers. Open one to decide." />
      <FilterPills label="Filter returns" options={Object.keys(TABS)} value={tab} onChange={setTab} />
      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-4">
          {placeholder ?? (items.length === 0 ? <EmptyState title="No returns here" body="Return requests from customers appear here." /> : <ReturnsTable returns={items} customers={customers} onOpen={setOpen} />)}
          {moreButton}
        </div>
        <ApprovalCard />
      </div>
      {open && <ReturnDrawer key={open} number={open} onClose={close} onChanged={() => { void reload(); refreshCounts(); }} />}
    </>
  );
}
