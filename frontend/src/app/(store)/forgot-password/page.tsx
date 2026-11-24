import type { Metadata } from "next";
import { Suspense } from "react";
import { ForgotView } from "@/components/auth/ForgotView";

export const metadata: Metadata = { title: "Forgot password", description: "Reset your Freya password with a code sent to your phone.", robots: { index: false } };

export default function Page() {
  return (
    <div className="container-page py-8 md:py-12">
      <Suspense fallback={null}><ForgotView /></Suspense>
    </div>
  );
}
