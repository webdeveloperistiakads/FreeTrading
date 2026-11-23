import type { Metadata } from "next";
import { MinimalChrome } from "@/components/errors/ClientChrome";
import { MaintenanceView } from "@/components/errors/ErrorViews";

export const metadata: Metadata = { title: "Down for maintenance", robots: { index: false, follow: false } };
export const dynamic = "force-dynamic";

/**
 * Shown for every URL while NEXT_PUBLIC_MAINTENANCE=true: middleware rewrites to this page with status 503 and a Retry-After header.
 * NEXT_PUBLIC_MAINTENANCE_END (an ISO date, e.g. 2026-11-24T11:40:00+06:00) drives the countdown.
 */
export default function MaintenancePage() {
  return (
    <MinimalChrome>
      <MaintenanceView end={process.env.NEXT_PUBLIC_MAINTENANCE_END} chrome={64} />
    </MinimalChrome>
  );
}
