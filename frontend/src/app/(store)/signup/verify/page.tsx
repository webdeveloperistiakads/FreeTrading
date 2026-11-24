import type { Metadata } from "next";
import { Suspense } from "react";
import { SignupView } from "@/components/auth/SignupView";

export const metadata: Metadata = { title: "Create account", description: "Create your Freya account in under a minute.", robots: { index: false } };

export default function Page() {
  return (
    <div className="container-page py-8 md:py-12">
      <Suspense fallback={null}><SignupView /></Suspense>
    </div>
  );
}
