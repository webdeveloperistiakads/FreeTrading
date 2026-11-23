import type { Metadata } from "next";
import { CheckoutHeader } from "@/components/checkout/checkout-header";
import { OrderSuccessView } from "@/components/order/OrderSuccessView";
import { FooterCompact } from "@/components/layout/footer";

export const metadata: Metadata = { title: "Order placed", robots: { index: false, follow: false } };

export default async function OrderSuccessPage({ params }: { params: Promise<{ orderId: string }> }) {
  const { orderId } = await params;
  return (
    <>
      <CheckoutHeader step={3} />
      <main id="main" className="container-page py-10">
        <OrderSuccessView orderId={decodeURIComponent(orderId)} />
      </main>
      <FooterCompact />
    </>
  );
}
