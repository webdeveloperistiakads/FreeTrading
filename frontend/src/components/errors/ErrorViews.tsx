"use client";

import { Link } from "@/lib/view-transitions";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowClockwise, Bell, Copy, DeviceMobile, House, MagnifyingGlass, Truck, Check } from "@/components/ui/icons";
import { ErrorLayout } from "@/components/errors/ErrorLayout";
import { ErrorCode } from "@/components/errors/ErrorStage";
import { ErrorTruck } from "@/components/errors/ErrorTruck";
import { TrackingSteps } from "@/components/errors/TrackingSteps";
import { ParcelGlyph, PinGlyph, WarningRingGlyph, WifiOffGlyph } from "@/components/errors/glyphs";
import { Money } from "@/components/ui/money";
import { Photo } from "@/components/ui/photo";
import { useToast } from "@/components/ui/overlays";
import { closestPage } from "@/lib/closest-page";
import type { Product } from "@/types";

const btn = "er-btn er-btn-lg";

/* ------------------------------------------------------------------ 404 */
export function NotFoundView({ chrome }: { chrome?: number }) {
  const pathname = usePathname();
  const [guess, setGuess] = useState<{ label: string; href: string } | null>(null);
  useEffect(() => {
    let live = true;
    void closestPage(pathname).then((g) => live && setGuess(g));
    return () => {
      live = false;
    };
  }, [pathname]);
  return (
    <ErrorLayout
      chrome={chrome}
      eyebrow="Error 404 · Page not found"
      headline={<>This address isn’t on our <em>delivery map.</em></>}
      lead="The page may have moved, or the link has a small typo. Search for what you need, or head back to the shop."
      hint={guess && <>Did you mean: <Link href={guess.href}>{guess.label}</Link>?</>}
      search
      chips
      actions={
        <>
          <Link href="/" className={`${btn} er-btn-primary`}><House size="1.125rem" aria-hidden="true" />Back to home</Link>
          <Link href="/track" className={`${btn} er-btn-ghost`}><Truck size="1.125rem" aria-hidden="true" />Track an order</Link>
        </>
      }
      visual={
        <>
          <ErrorCode left="4" right="4" label="Error 404" glyph={<PinGlyph />} />
          <ErrorTruck stopAt={330} />
          <TrackingSteps
            title="Parcel FT-404"
            subtitle="Your link → this page"
            tag="Address not found"
            steps={[
              { state: "done", title: "Link opened", sub: "@time" },
              { state: "done", title: "Route checked", sub: "@time" },
              { state: "done", title: "Searched the shop", sub: "@time" },
              { state: "err", title: "Page not found", sub: "Try search or home" },
            ]}
          />
        </>
      }
    />
  );
}

/* ------------------------------------------------------------------ 500 */
/** FT-XXXXX from the error digest (stable, so the same crash always shows the same reference). */
export function errorReference(seed: string | undefined): string {
  let h = 2166136261;
  for (const ch of seed || "unknown") h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return "FT-" + (h >>> 0).toString(36).toUpperCase().padStart(5, "0").slice(-5);
}

export function ServerErrorView({ digest, onRetry, chrome }: { digest?: string; onRetry?: () => void; chrome?: number }) {
  const ref = errorReference(digest);
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard?.writeText(ref).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };
  return (
    <ErrorLayout
      chrome={chrome}
      eyebrow="Error 500 · Something went wrong"
      headline={<>A hiccup at our <em>sorting hub.</em></>}
      lead="Something broke on our side, not yours. Your cart and orders are safe. Please try again in a moment."
      actions={
        <>
          <button type="button" onClick={onRetry} className={`${btn} er-btn-primary`}><ArrowClockwise size="1.125rem" aria-hidden="true" />Try again</button>
          {/* eslint-disable-next-line @next/next/no-html-link-for-pages -- a full page load clears the broken state */}
          <a href="/" className={`${btn} er-btn-ghost`}><House size="1.125rem" aria-hidden="true" />Back to home</a>
        </>
      }
      extra={
        <div className="er-ref" style={{ marginTop: 0 }}>
          Error reference <code>{ref}</code>
          <button type="button" onClick={copy} aria-label="Copy error reference">
            {copied ? <Check size="0.875rem" weight="bold" aria-hidden="true" /> : <Copy size="0.875rem" aria-hidden="true" />}
            {copied && <span role="status">Copied</span>}
          </button>
          {/* eslint-disable-next-line @next/next/no-html-link-for-pages -- a full page load, on purpose, from a crash screen */}
          · <a href="/contact">Contact support</a>
        </div>
      }
      visual={
        <>
          <ErrorCode left="5" right="0" label="Error 500" glyph={<WarningRingGlyph />} />
          <ErrorTruck stopAt={250} />
          <TrackingSteps
            title="Request status"
            subtitle="We’re already looking into it"
            tag="Delayed at hub"
            steps={[
              { state: "done", title: "Request received", sub: "@time" },
              { state: "err", title: "Processing", sub: "Error on our side" },
              { title: "Retry", sub: "Tap Try again" },
              { title: "Delivered", sub: "Back to shopping" },
            ]}
          />
        </>
      }
    />
  );
}

/* ------------------------------------------------------------------ offline */
const PROBE = "/brand/favicon-32.png";

export function OfflineView({ chrome }: { chrome?: number }) {
  const [checking, setChecking] = useState(false);
  const probe = useCallback(async () => {
    setChecking(true);
    try {
      const r = await fetch(`${PROBE}?t=${Date.now()}`, { cache: "no-store" });
      if (r.ok) location.reload();
    } catch {
      /* still offline */
    }
    setChecking(false);
  }, []);
  useEffect(() => {
    const onOnline = () => location.reload();
    window.addEventListener("online", onOnline);
    const id = window.setInterval(() => void probe(), 5000);
    return () => {
      window.removeEventListener("online", onOnline);
      window.clearInterval(id);
    };
  }, [probe]);
  return (
    <ErrorLayout
      chrome={chrome}
      eyebrow="No internet connection"
      headline={<>You’re <em>offline</em> right now.</>}
      lead="Check your Wi-Fi or mobile data. We’ll reload this page automatically as soon as you’re back online."
      actions={
        <>
          <button type="button" onClick={() => void probe()} className={`${btn} er-btn-primary`}><ArrowClockwise size="1.125rem" aria-hidden="true" className={checking ? "er-spin" : undefined} />Retry now</button>
          <Link href="/cart" className={`${btn} er-btn-ghost`}><DeviceMobile size="1.125rem" aria-hidden="true" />View saved cart</Link>
        </>
      }
      extra={
        <div className="er-ref" style={{ marginTop: 0 }} role="status">
          <ArrowClockwise size="0.875rem" className="er-spin" aria-hidden="true" /> Reconnecting automatically…
        </div>
      }
      visual={
        <>
          <div className="er-code"><div className="er-glyph" style={{ width: 190, height: 190 }}><WifiOffGlyph /></div></div>
          <ErrorTruck stopAt={200} />
          <TrackingSteps
            title="Connection"
            subtitle="Checking every 5 seconds"
            tag="Waiting for signal"
            steps={[
              { state: "done", title: "Page opened", sub: "@time" },
              { state: "err", title: "Network", sub: "No connection" },
              { title: "Reconnect", sub: "Automatic" },
              { title: "Reload", sub: "Automatic" },
            ]}
          />
        </>
      }
    />
  );
}

/* ------------------------------------------------------------------ maintenance */
const pad = (n: number) => String(Math.max(0, n)).padStart(2, "0");

export function MaintenanceView({ end, chrome }: { end?: string; chrome?: number }) {
  const endMs = end ? Date.parse(end) : NaN;
  const hasEnd = Number.isFinite(endMs);
  const [left, setLeft] = useState<number | null>(null);
  const [notify, setNotify] = useState(false);
  const [contact, setContact] = useState("");
  useEffect(() => {
    if (!hasEnd) return;
    const tick = () => setLeft(Math.max(0, Math.floor((endMs - Date.now()) / 1000)));
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [endMs, hasEnd]);
  const h = left === null ? null : Math.floor(left / 3600);
  const m = left === null ? null : Math.floor((left % 3600) / 60);
  const s = left === null ? null : left % 60;
  const [backAt, setBackAt] = useState("");
  useEffect(() => {
    if (hasEnd) setBackAt(new Date(endMs).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }));
  }, [endMs, hasEnd]);
  return (
    <ErrorLayout
      chrome={chrome}
      eyebrow="Scheduled maintenance"
      headline={<>We’re restocking <em>the shelves.</em></>}
      lead="Freya Trading is getting a quick upgrade. Orders already placed are still on their way. We’ll be back shortly."
      hint={undefined}
      actions={
        <>
          <button type="button" onClick={() => setNotify((v) => !v)} aria-expanded={notify} className={`${btn} er-btn-primary`}><Bell size="1.125rem" aria-hidden="true" />Notify me</button>
          <Link href="/track" className={`${btn} er-btn-ghost`}><Truck size="1.125rem" aria-hidden="true" />Track an order</Link>
        </>
      }
      extra={
        notify ? (
          <form
            className="er-notify"
            style={{ margin: 0 }}
            onSubmit={(e) => {
              e.preventDefault();
              if (!contact.trim()) return;
              useToast.getState().push("Thanks, we’ll let you know when we’re back");
              setNotify(false);
              setContact("");
            }}
          >
            <input value={contact} onChange={(e) => setContact(e.target.value)} placeholder="Email or phone number" aria-label="Email or phone number" autoFocus />
            <button type="submit" className="er-btn er-btn-primary">Notify me</button>
          </form>
        ) : undefined
      }
      visual={
        <>
          <div className="er-code" style={{ height: "auto", padding: "14px 0 6px", flexDirection: "column", gap: 14 }}>
            <div className="er-glyph" style={{ width: 120, height: 136 }}><ParcelGlyph /></div>
            {hasEnd && (
              <div className="er-countdown" role="timer" aria-label="Time until we are back">
                <div><b>{h === null ? "--" : pad(h)}</b><small>Hours</small></div>
                <div><b>{m === null ? "--" : pad(m)}</b><small>Minutes</small></div>
                <div><b>{s === null ? "--" : pad(s)}</b><small>Seconds</small></div>
              </div>
            )}
          </div>
          <TrackingSteps
            title="Upgrade progress"
            subtitle={hasEnd && backAt ? `Back at about ${backAt}` : "Back shortly"}
            tag="In progress"
            steps={[
              { state: "done", title: "Backup", sub: "Done" },
              { state: "done", title: "Upgrade", sub: "Done" },
              { state: "err", title: "Final checks", sub: "Running now" },
              { title: "Back online", sub: "Soon" },
            ]}
          />
        </>
      }
    />
  );
}

/* ------------------------------------------------------------------ 410 */
export interface GoneProduct {
  title: string;
  price: number;
  sellerName: string;
  image?: string;
  categorySlug: string;
}

export function GoneView({ product, similar, chrome }: { product: GoneProduct; similar: Product[]; chrome?: number }) {
  return (
    <ErrorLayout
      chrome={chrome}
      eyebrow="Product no longer available"
      headline={<>This product has <em>left the shelf.</em></>}
      lead="The seller removed this listing or it sold out for good. Here are similar products from verified sellers."
      actions={
        <>
          <Link href={`/c/${product.categorySlug}`} className={`${btn} er-btn-primary`}><MagnifyingGlass size="1.125rem" aria-hidden="true" />See similar products</Link>
          <Link href="/" className={`${btn} er-btn-ghost`}><House size="1.125rem" aria-hidden="true" />Back to home</Link>
        </>
      }
      visual={
        <>
          <div className="er-gone">
            <div className="er-gone-ph"><Photo src={product.image} alt="" fallbackFor={product.categorySlug} sizes="96px" className="size-full" /></div>
            <div>
              <span className="er-pill-off">No longer listed</span>
              <div style={{ fontWeight: 700, fontSize: 15 }}>{product.title}</div>
              <s><Money amount={product.price} /></s> <span style={{ fontSize: 12, color: "var(--muted)" }}>· {product.sellerName}</span>
            </div>
          </div>
          <div className="er-similar-label">Similar from verified sellers</div>
          <div className="er-similar">
            {similar.slice(0, 3).map((p) => (
              <Link key={p.id} href={`/p/${p.slug}`} className="er-mini">
                <div className="er-mini-ph"><Photo src={p.images?.[0]} alt="" fallbackFor={p.categorySlug} sizes="160px" className="size-full" /></div>
                <p><b>{p.title}</b><span><Money amount={p.price} /></span></p>
              </Link>
            ))}
          </div>
        </>
      }
    />
  );
}
