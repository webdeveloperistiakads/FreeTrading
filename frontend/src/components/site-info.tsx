"use client";

import { createContext, useContext } from "react";
import { SITE_DOMAIN } from "@/config/site-url";
import { emptySiteInfo, type SiteInfo } from "@/lib/company";
import { setDeliveryFees } from "@/lib/pricing";

const Context = createContext<SiteInfo>(emptySiteInfo(SITE_DOMAIN));

/** Company details for client components. The root layout reads them from the backend. */
export function SiteInfoProvider({ value, children }: { value: SiteInfo; children: React.ReactNode }) {
  // before the children render, on the server and in the browser alike
  setDeliveryFees(value.delivery_inside_poisha, value.delivery_outside_poisha);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export const useSiteInfo = () => useContext(Context);
