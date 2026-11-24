import type { Metadata } from "next";
import { Suspense } from "react";
import { LoginView } from "@/components/auth/LoginView";

export const metadata: Metadata = { title: "Log in", description: "Log in to add to cart, place orders and track them.", robots: { index: false } };

export default function Page() {
  return (
    <div className="container-page py-8 md:py-12">
      <Suspense fallback={null}><LoginView /></Suspense>
    </div>
  );
}
