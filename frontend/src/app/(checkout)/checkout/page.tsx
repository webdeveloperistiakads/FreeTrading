import type { Metadata } from "next";
import { CheckoutHeader } from "@/components/checkout/checkout-header";
import { CheckoutView } from "@/components/checkout/checkout-view";
import { FooterCompact } from "@/components/layout/footer";

export const metadata: Metadata = { title: "Checkout", robots: { index: false } };

export default function CheckoutPage() {
  return (
    <>
      <CheckoutHeader step={2} />
      <main id="main" className="container-page py-6">
        <CheckoutView />
      </main>
      <FooterCompact />
    </>
  );
}

