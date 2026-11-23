"use client";

import { useEffect, useState } from "react";
import { GoneView, MaintenanceView, NotFoundView, OfflineView, ServerErrorView } from "@/components/errors/ErrorViews";
import type { Product } from "@/types";

const tabs = ["404", "500", "offline", "maintenance", "gone"] as const;
type Tab = (typeof tabs)[number];

export function DevErrors({ similar }: { similar: Product[] }) {
  const [tab, setTab] = useState<Tab>("404");
  useEffect(() => {
    const s = new URLSearchParams(location.search).get("s") as Tab | null;
    if (s && tabs.includes(s)) setTab(s);
  }, []);
  const end = new Date(Date.now() + 42 * 60_000 + 18_000).toISOString();
  return (
    <>
      {tab === "404" && <NotFoundView chrome={0} />}
      {tab === "500" && <ServerErrorView digest="demo-digest" onRetry={() => setTab("404")} chrome={0} />}
      {tab === "offline" && <OfflineView chrome={0} />}
      {tab === "maintenance" && <MaintenanceView end={end} chrome={0} />}
      {tab === "gone" && <GoneView product={{ title: "Argan hair oil, 200 ml", price: 560, image: "/images/products/hair-oil-200-ml-beauty-1.jpg", categorySlug: "beauty", sellerName: "Glow Mart" }} similar={similar} chrome={0} />}
      <nav aria-label="Error states" style={{ position: "fixed", right: 16, bottom: 16, zIndex: 50, display: "flex", gap: 6, flexWrap: "wrap", padding: 6, borderRadius: 12, background: "var(--surface)", border: "1px solid var(--border)", boxShadow: "0 10px 30px rgb(0 0 0 / 0.25)", maxWidth: "calc(100vw - 32px)" }}>
        {tabs.map((t) => (
          <button key={t} type="button" onClick={() => setTab(t)} style={{ font: "inherit", fontSize: 12, fontWeight: 600, padding: "7px 10px", borderRadius: 8, border: 0, cursor: "pointer", background: t === tab ? "var(--brand)" : "transparent", color: t === tab ? "#fff" : "var(--muted)" }}>
            {t}
          </button>
        ))}
      </nav>
    </>
  );
}
