"use client";

import { useRef } from "react";
import { useSplashOnce } from "@/hooks/useSplashOnce";

/**
 * The home-page loader: the Freya logo turns into a delivery truck that drives away and wipes the overlay off, revealing
 * the page. The overlay is plain HTML (the SVG comes in as children from a server component, see truck-splash.svg.tsx) and is
 * switched on by html[data-truck]; the page renders underneath from the start, so SEO and LCP are unaffected. The timeline
 * is lazy-loaded (see useSplashOnce). Styles: globals.css, "Truck splash".
 */
export function TruckSplash({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useSplashOnce(ref);
  return (
    <div id="ft-truck" ref={ref} aria-hidden="true">
      {children}
    </div>
  );
}
