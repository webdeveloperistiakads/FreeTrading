import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { CheckoutHeader } from "@/components/checkout/checkout-header";
import { PaymentReturnView } from "@/components/order/PaymentReturnView";
import { FooterCompact } from "@/components/layout/footer";
import { getSiteInfo } from "@/lib/api/site-info";

export const metadata: Metadata = { title: "Payment", robots: { index: false, follow: false } };
// the payment company sends people back here: never a stored copy
export const dynamic = "force-dynamic";

/** /order/payment/[number]: where an online payment comes back to. It does not exist while online payments are off. */
export default async function OrderPaymentPage({ params }: { params: Promise<{ number: string }> }) {
  const { number } = await params;
  if (!(await getSiteInfo()).online_payment_methods.length) notFound();
  return (
    <>
      <CheckoutHeader step={3} />
      <main id="main" className="container-page py-10">
        <PaymentReturnView number={decodeURIComponent(number)} />
      </main>
      <FooterCompact />
    </>
  );
}
