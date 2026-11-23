import type { Metadata } from "next";
import { MinimalChrome } from "@/components/errors/ClientChrome";
import { OfflineView } from "@/components/errors/ErrorViews";

export const metadata: Metadata = { title: "You're offline", robots: { index: false, follow: false } };

/** Offline fallback page (also usable as a service-worker fallback). The live offline overlay is OfflineGate in the root layout. */
export default function OfflinePage() {
  return (
    <MinimalChrome>
      <OfflineView chrome={64} />
    </MinimalChrome>
  );
}
