"use client";

import { Link } from "@/lib/view-transitions";
import { notFound, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Check, Copy, Truck } from "@/components/ui/icons";
import { EmptyState, Skeleton } from "@/components/ui/primitives";
import { ButtonLink } from "@/components/ui/button";
import { SuccessCheck } from "@/components/order/SuccessCheck";
import { OrderFacts } from "@/components/order/OrderFacts";
import { OrderProgress } from "@/components/order/OrderProgress";
import { InvoicePrinter } from "@/components/invoice/InvoicePrinter";
import { InvoiceActions } from "@/components/invoice/InvoiceActions";
import { formatPhone, type InvoiceDocument } from "@/lib/invoice/model";
import { downloadServerInvoice, fetchOrder, toInvoiceDocument } from "@/lib/api/orders";
import { ApiError } from "@/lib/api/client";
import { paymentPage } from "@/lib/api/payments";
import "./order-success.css";

/** /order/success/[orderId]: the thank-you screen and the invoice. An unknown order id is a 404. */
export function OrderSuccessView({ orderId }: { orderId: string }) {
  const router = useRouter();
  const [invoice, setInvoice] = useState<InvoiceDocument | null | undefined>(undefined);
  const [failed, setFailed] = useState<{ login: boolean; text: string } | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let live = true;
    fetchOrder(orderId).then(
      (order) => {
        if (!live) return;
        // not paid yet: that is the payment page's story, not a thank-you
        if (order.awaiting_payment) router.replace(paymentPage(orderId));
        else setInvoice(toInvoiceDocument(order));
      },
      (error: Error) => {
        if (!live) return;
        const status = error instanceof ApiError ? error.status : 0;
        if (status === 404) setInvoice(null);
        else setFailed({ login: status === 401, text: error.message });
      },
    );
    return () => {
      live = false;
    };
  }, [orderId, router]);

  if (failed) {
    return failed.login ? (
      <EmptyState title="Log in to see this order" body={`Order ${orderId} is shown to the account that placed it.`} action={<ButtonLink href={`/login?next=${encodeURIComponent(`/order/success/${orderId}`)}`}>Log in</ButtonLink>} />
    ) : (
      <EmptyState title="Your order is placed" body={`Order ${orderId}. We could not load its details just now: ${failed.text}`} action={<ButtonLink href="/account/orders">My orders</ButtonLink>} />
    );
  }
  if (invoice === undefined) return <Skeleton className="mx-auto h-96 max-w-3xl" />;
  if (invoice === null) notFound();

  const first = invoice.customer.name.split(" ")[0] ?? invoice.customer.name;
  const copy = () => {
    void navigator.clipboard?.writeText(orderId).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="os">
      <SuccessCheck />
      <div className="os-fade" style={{ animationDelay: "1.5s" }}>
        <h1>Thank you, {first}! Your order is placed.</h1>
        <p className="os-lead">{invoice.online
          ? `Your payment arrived. We send an SMS to ${formatPhone(invoice.customer.phone)}. Give the rider no money.`
          : `We'll send an SMS to ${formatPhone(invoice.customer.phone)} to confirm your order before it ships. Pay the rider in cash when it arrives.`}</p>
        <div className="os-oid">
          Order number <b>{orderId}</b>
          <button type="button" className="os-copy" onClick={copy} aria-label="Copy order number">
            {copied ? <Check size="0.875rem" weight="bold" aria-hidden="true" /> : <Copy size="0.875rem" aria-hidden="true" />}
            <span role="status">{copied ? "Copied" : "Copy"}</span>
          </button>
        </div>
      </div>

      <OrderFacts zone={invoice.zone} placedAt={invoice.issuedAt} area={invoice.customer.area} district={invoice.customer.district} total={invoice.total} paidOnline={invoice.online} />
      <OrderProgress placedAt={invoice.issuedAt} seller={invoice.seller.name} courier={invoice.seller.courier} />

      <div className="os-actions os-fade" style={{ animationDelay: "1.9s" }}>
        <Link href={`/track?id=${encodeURIComponent(orderId)}`} className="os-btn os-btn-primary"><Truck size="1.125rem" aria-hidden="true" />Track my order</Link>
        <Link href="/" className="os-btn os-btn-ghost">Continue shopping</Link>
      </div>

      <section aria-labelledby="your-invoice" className="os-fade" style={{ animationDelay: "2.05s" }}>
        <div className="inv-toolbar">
          <div>
            <h2 id="your-invoice">Your invoice</h2>
            <p>A copy is saved in your account under Invoices</p>
          </div>
          <InvoiceActions invoice={invoice} onDownload={() => downloadServerInvoice(orderId)} />
        </div>
        <InvoicePrinter invoice={invoice} />
      </section>
    </div>
  );
}
