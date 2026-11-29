"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, ButtonLink } from "@/components/ui/button";
import { EmptyState, Skeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlays";
import { checkPayment, METHOD_NAMES, retryPayment, type OrderPayment } from "@/lib/api/payments";
import { ApiError } from "@/lib/api/client";

const at = (iso: string) => new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Dhaka" });

const HEADLINE: Record<string, string> = {
  failed: "The payment did not go through",
  cancelled: "The payment was cancelled",
};

/** The page after the payment page. It asks our server, which asks the payment company: the address of this page is never believed. */
export function PaymentReturnView({ number }: { number: string }) {
  const router = useRouter();
  const push = useToast((s) => s.push);
  const [payment, setPayment] = useState<OrderPayment | null>(null);
  const [failed, setFailed] = useState<{ status: number; text: string } | null>(null);
  const [busy, setBusy] = useState<"check" | "pay" | null>("check");

  const check = useCallback(async () => {
    setBusy("check");
    try {
      const found = await checkPayment(number);
      setPayment(found);
      setFailed(null);
      if (found.state === "paid") router.replace(`/order/success/${encodeURIComponent(number)}`);
    } catch (error) {
      setFailed({ status: error instanceof ApiError ? error.status : 0, text: (error as Error).message });
    }
    setBusy(null);
  }, [number, router]);
  useEffect(() => void check(), [check]);

  const payAgain = async () => {
    setBusy("pay");
    try {
      const next = await retryPayment(number);
      setPayment(next);
      if (next.redirect_url) {
        window.location.assign(next.redirect_url);
        return;
      }
      if (next.state === "paid") router.replace(`/order/success/${encodeURIComponent(number)}`);
    } catch (error) {
      push((error as Error).message, "error");
      await check();
    }
    setBusy(null);
  };

  const orders = <ButtonLink href="/account/orders" variant="outline">My orders</ButtonLink>;
  if (failed) {
    if (failed.status === 401) {
      return <EmptyState title="Log in to see this payment" body={`Order ${number} is shown to the account that placed it.`} action={<ButtonLink href={`/login?next=${encodeURIComponent(`/order/payment/${number}`)}`}>Log in</ButtonLink>} />;
    }
    return <EmptyState title="We could not check the payment" body={`Order ${number}. ${failed.text}`} action={<Button loading={busy === "check"} onClick={() => void check()}>Check again</Button>} />;
  }
  if (!payment || payment.state === "paid") {
    return (
      <div className="mx-auto max-w-xl space-y-4" role="status">
        <p className="text-center text-muted">Checking your payment…</p>
        <Skeleton className="h-56" />
      </div>
    );
  }

  const method = METHOD_NAMES[payment.method];
  const title =
    payment.state === "review" ? "We need to look at your payment"
      : payment.state === "closed" ? "This order was cancelled"
        : (HEADLINE[payment.last_attempt ?? ""] ?? "Waiting for your payment");
  const body =
    payment.state === "review"
      ? "Money arrived that does not match this order. We will check it and contact you. You can also pay again."
      : payment.state === "closed"
        ? "It was not paid in time or it was cancelled, and its items were released. If money left your account, we will send it back."
        : `${payment.total_display} by ${method}. We keep your items until ${payment.pay_by ? at(payment.pay_by) : "the time runs out"}.`;
  return (
    <section aria-labelledby="payment-title" className="mx-auto max-w-xl space-y-5 rounded-card border border-line bg-surface p-6 text-center md:p-8">
      <h1 id="payment-title" className="text-[1.625rem]">{title}</h1>
      <p role="status" className="text-muted">{body}</p>
      <p className="text-sm">Order number <b>{payment.order_number}</b></p>
      <div className="flex flex-wrap justify-center gap-3">
        {payment.can_pay && <Button loading={busy === "pay"} disabled={busy !== null} onClick={() => void payAgain()}>Pay again</Button>}
        {payment.state !== "closed" && <Button variant="outline" loading={busy === "check"} disabled={busy !== null} onClick={() => void check()}>I have paid, check again</Button>}
        {payment.state === "closed" && <ButtonLink href="/">Continue shopping</ButtonLink>}
        {orders}
      </div>
    </section>
  );
}
