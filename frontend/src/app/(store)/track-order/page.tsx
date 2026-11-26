import type { Metadata } from "next";
import { Suspense } from "react";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { StepsSection, TextBlock } from "@/components/info/sections";
import { TrackOrderView } from "@/components/info/TrackOrderView";
import { trackOrder as cStatic } from "@/lib/content/footer-pages";
import { getFooterPage } from "@/lib/api";

// The text comes from the backend (GET /pages/track-order); the built-in text is used if it cannot be reached.
export const revalidate = 60;

export async function generateMetadata(): Promise<Metadata> {
  const c = await getFooterPage("track-order", cStatic);
  return { title: c.meta.title, description: c.meta.lead };
}

export default async function TrackOrderPage() {
  const c = await getFooterPage("track-order", cStatic);
  return (
    <InfoPageLayout meta={c.meta}>
      <Suspense fallback={null}>
        <TrackOrderView />
      </Suspense>
      <StepsSection heading={c.stepsHeading} steps={c.steps} />
      <TextBlock heading={c.notFoundBlock.heading} paragraphs={c.notFoundBlock.paragraphs} />
    </InfoPageLayout>
  );
}
