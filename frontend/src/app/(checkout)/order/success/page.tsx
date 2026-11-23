import type { Metadata } from "next";
import { Suspense } from "react";
import { CheckoutHeader } from "@/components/checkout/checkout-header";
import { OrderSuccess } from "@/components/checkout/order-success";
import { FooterCompact } from "@/components/layout/footer";

export const metadata: Metadata = { title: "Order placed", robots: { index: false } };

export default function OrderSuccessPage() {
  return (
    <>
      <CheckoutHeader step={3} />
      <main id="main" className="container-page py-10">
        <Suspense>
          <OrderSuccess />
        </Suspense>
      </main>
      <FooterCompact />
    </>
  );
}
