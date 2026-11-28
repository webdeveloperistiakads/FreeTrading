"use client";

import { createContext, useContext } from "react";
import { SITE_DOMAIN } from "@/config/site-url";
import { emptySiteInfo, type SiteInfo } from "@/lib/company";

const Context = createContext<SiteInfo>(emptySiteInfo(SITE_DOMAIN));

/** Company details for client components. The root layout reads them from the backend. */
export function SiteInfoProvider({ value, children }: { value: SiteInfo; children: React.ReactNode }) {
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export const useSiteInfo = () => useContext(Context);
