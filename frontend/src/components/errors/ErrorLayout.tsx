"use client";

import { Link } from "@/lib/view-transitions";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { CookingPot, DeviceMobile, Drop, Lightning, MagnifyingGlass, TShirt, type Icon } from "@/components/ui/icons";
import { ErrorStage } from "@/components/errors/ErrorStage";
import "./errors.css";

const popular: { label: string; href: string; icon: Icon }[] = [
  { label: "Mobiles", href: "/c/mobiles", icon: DeviceMobile },
  { label: "Fashion", href: "/c/fashion", icon: TShirt },
  { label: "Home & kitchen", href: "/c/home-kitchen", icon: CookingPot },
  { label: "Beauty", href: "/c/beauty", icon: Drop },
  { label: "Flash sale", href: "/flash-sale", icon: Lightning },
];

function ErrorSearch() {
  const router = useRouter();
  const [q, setQ] = useState("");
  return (
    <form
      className="er-search er-fade er-d3"
      role="search"
      onSubmit={(e) => {
        e.preventDefault();
        router.push(`/search?q=${encodeURIComponent(q.trim())}`);
      }}
    >
      <MagnifyingGlass size="1.125rem" aria-hidden="true" />
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search products, brands or stores" aria-label="Search products" />
      <button type="submit" className="er-btn er-btn-primary">Search</button>
    </form>
  );
}

/** Shared template for every error page: text on the left, the stage card on the right (the card goes first below 900px). */
export function ErrorLayout({
  eyebrow,
  headline,
  lead,
  hint,
  search,
  actions,
  extra,
  chips,
  visual,
  chrome,
}: {
  eyebrow: string;
  headline: React.ReactNode;
  lead: string;
  hint?: React.ReactNode;
  search?: boolean;
  actions: React.ReactNode;
  /** Shown under the buttons (error reference, "reconnecting", notify form). */
  extra?: React.ReactNode;
  chips?: boolean;
  visual: React.ReactNode;
  /** Pixels taken by header and footer chrome, so the page is as tall as the viewport minus the header. */
  chrome?: number;
}) {
  // Next re-applies the server-rendered data-theme while hydrating an unmatched-route 404, which drops the saved theme.
  useEffect(() => {
    try {
      const t = localStorage.getItem("freya-theme");
      const r = t === "light" || t === "dark" ? t : t === "system" && matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
      if (document.documentElement.dataset.theme !== r) document.documentElement.dataset.theme = r;
    } catch {}
  }, []);
  return (
    <div className="er" style={chrome !== undefined ? ({ "--er-chrome": `${chrome}px` } as React.CSSProperties) : undefined}>
      <div className="er-wrap">
        <section>
          <div className="er-fade er-d1">
            <span className="er-eyebrow"><i aria-hidden="true" />{eyebrow}</span>
          </div>
          <h1 className="er-fade er-d2">{headline}</h1>
          <p className="er-lead er-fade er-d3">{lead}</p>
          {hint && <p className="er-hint er-fade er-d3">{hint}</p>}
          {search && <ErrorSearch />}
          <div className="er-actions er-fade er-d4">{actions}</div>
          {chips && (
            <div className="er-fade er-d5">
              <div className="er-chips-label">Popular right now</div>
              <div className="er-chips">
                {popular.map(({ label, href, icon: I }) => (
                  <Link key={href} href={href} className="er-chip">
                    <I size="0.9375rem" weight="regular" aria-hidden="true" />
                    {label}
                  </Link>
                ))}
              </div>
            </div>
          )}
          {extra && <div className="er-fade er-d5">{extra}</div>}
        </section>
        <section className="er-visual er-fade er-d2">
          <ErrorStage>{visual}</ErrorStage>
        </section>
      </div>
    </div>
  );
}
