"use client";

import { Link } from "@/lib/view-transitions";
import { notFound } from "next/navigation";
import { useEffect, useState } from "react";
import { Check, Copy, Truck } from "@/components/ui/icons";
import { Skeleton } from "@/components/ui/primitives";
import { SuccessCheck } from "@/components/order/SuccessCheck";
import { OrderFacts } from "@/components/order/OrderFacts";
import { OrderProgress } from "@/components/order/OrderProgress";
import { InvoicePrinter } from "@/components/invoice/InvoicePrinter";
import { InvoiceActions } from "@/components/invoice/InvoiceActions";
import { formatPhone, type InvoiceDocument } from "@/lib/invoice/model";
import { getInvoiceByOrderId } from "@/store/orders";
import "./order-success.css";

/** /order/success/[orderId]: the thank-you screen and the invoice. An unknown order id is a 404. */
export function OrderSuccessView({ orderId }: { orderId: string }) {
  const [invoice, setInvoice] = useState<InvoiceDocument | null | undefined>(undefined);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let live = true;
    void getInvoiceByOrderId(orderId).then((i) => live && setInvoice(i));
    return () => {
      live = false;
    };
  }, [orderId]);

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
        <p className="os-lead">We&apos;ll send an SMS to {formatPhone(invoice.customer.phone)} to confirm your order before it ships. Pay the rider in cash when it arrives.</p>
        <div className="os-oid">
          Order number <b>{orderId}</b>
          <button type="button" className="os-copy" onClick={copy} aria-label="Copy order number">
            {copied ? <Check size="0.875rem" weight="bold" aria-hidden="true" /> : <Copy size="0.875rem" aria-hidden="true" />}
            <span role="status">{copied ? "Copied" : "Copy"}</span>
          </button>
        </div>
      </div>

      <OrderFacts zone={invoice.zone} placedAt={invoice.issuedAt} area={invoice.customer.area} district={invoice.customer.district} total={invoice.total} />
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
          <InvoiceActions invoice={invoice} />
        </div>
        <InvoicePrinter invoice={invoice} />
      </section>
    </div>
  );
}
