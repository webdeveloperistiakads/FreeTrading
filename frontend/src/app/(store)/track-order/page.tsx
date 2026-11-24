import type { Metadata } from "next";
import { Suspense } from "react";
import { InfoPageLayout } from "@/components/info/InfoPageLayout";
import { StepsSection, TextBlock } from "@/components/info/sections";
import { TrackOrderView } from "@/components/info/TrackOrderView";
import { trackOrder as c } from "@/lib/content/footer-pages";

export const metadata: Metadata = { title: c.meta.title, description: c.meta.lead };

export default function TrackOrderPage() {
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
