import type { Metadata } from "next";
import { SiteChrome } from "@/components/errors/SiteChrome";
import { NotFoundView } from "@/components/errors/ErrorViews";

// Next sets the HTTP status to 404 for this page.
export const metadata: Metadata = { title: "Page not found", robots: { index: false, follow: false } };

export default function NotFound() {
  return (
    <SiteChrome>
      <NotFoundView />
    </SiteChrome>
  );
}
