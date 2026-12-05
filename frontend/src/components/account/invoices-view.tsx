"use client";

import { useCallback, useEffect, useState } from "react";
import { downloadServerInvoice, listOrders } from "@/lib/api/orders";
import { formatDate } from "@/lib/format";
import { Money } from "@/components/ui/money";
import { Button, ButtonLink } from "@/components/ui/button";
import { useToast } from "@/components/ui/overlays";
import { EmptyState, Skeleton } from "@/components/ui/primitives";
import { DownloadSimple } from "@/components/ui/icons";
import type { Order } from "@/types";

/** /account/invoices: one invoice per order, downloaded as the PDF the server made. */
export function InvoicesView() {
  const push = useToast((s) => s.push);
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setOrders((await listOrders()).filter((o) => o.invoiceNo));
      setFailed(null);
    } catch (error) {
      setFailed((error as Error).message);
    }
  }, []);
  useEffect(() => void load(), [load]);

  const download = async (number: string) => {
    setBusy(number);
    try {
      await downloadServerInvoice(number);
    } catch (error) {
      push((error as Error).message, "error");
    }
    setBusy(null);
  };

  if (failed && !orders) return <EmptyState title="We could not load your invoices" body={failed} action={<Button onClick={() => void load()}>Try again</Button>} />;
  if (!orders) return <div className="space-y-4"><Skeleton className="h-10 w-64" /><Skeleton className="h-48" /></div>;

  return (
    <div className="space-y-6">
      <h1 className="text-[1.875rem] md:text-[2.25rem]">Invoices</h1>
      {orders.length === 0 ? (
        <EmptyState title="No invoices yet" body="Your invoices appear here after you place an order." action={<ButtonLink href="/">Start shopping</ButtonLink>} />
      ) : (
        <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
          {orders.map((o) => (
            <li key={o.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div className="min-w-0">
                <div className="font-semibold">{o.invoiceNo}</div>
                <div className="text-[0.8125rem] text-muted">Order {o.id} · {formatDate(o.placedAt)}{o.status === "cancelled" && " · Cancelled"}</div>
              </div>
              <div className="flex items-center gap-4">
                <Money amount={o.codAmount} className="font-bold" />
                <Button variant="outline" size="sm" loading={busy === o.id} onClick={() => void download(o.id)}><DownloadSimple size="1rem" aria-hidden="true" /> Download PDF</Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
