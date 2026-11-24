"use client";

import { ArrowCounterClockwise, Heart, Money, Truck } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { Logo, LogoMark } from "@/components/brand/Logo";
import { useToast } from "@/components/ui/overlays";
import { Button } from "@/components/forms";
import "./auth.css";

const headings = {
  login: "Your cart, orders and wishlist are waiting",
  signup1: "Shop from 12,000+ trusted sellers across Bangladesh",
  signup2: "One quick check keeps your account safe",
  signup3: "Enjoy fast delivery and easy returns",
} as const;
export type PanelVariant = keyof typeof headings;

const tiles = [
  { icon: Truck, t: "Track every order live", s: "From packing to your door" },
  { icon: Money, t: "Cash on delivery", s: "All over Bangladesh" },
  { icon: ArrowCounterClockwise, t: "Easy 7 day returns", s: "Free pickup from home" },
  { icon: Heart, t: "Wishlist and saved addresses", s: "Check out in seconds" },
];

/** Right-hand brand panel (dark in both themes). Hidden under 760px. */
export function AuthPanel({ variant }: { variant: PanelVariant }) {
  return (
    <aside className="au-panel" aria-hidden={false}>
      <LogoMark size="16rem" className="au-mark" />
      <div>
        <span className="au-kicker">Freya Trading</span>
        <h2>{headings[variant]}</h2>
        <div className="au-tiles">
          {tiles.map((t) => (
            <div key={t.t} className="au-tile"><t.icon size="1.4rem" aria-hidden="true" /><b>{t.t}</b><span>{t.s}</span></div>
          ))}
        </div>
      </div>
      <div className="grid gap-3">
        <div className="au-glass au-order">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/images/products/wireless-earbuds-1.jpg" alt="" />
          <div><b>Wireless earbuds, active noise cancelling</b><small>Arriving today · Out for delivery</small></div>
          <span className="au-price">৳1,290</span>
          <div className="au-prog" aria-hidden="true"><i className="on" /><i className="on" /><i className="on" /><i /></div>
        </div>
        <figure className="au-glass au-quote">
          &ldquo;I ordered at night and the parcel was at my door the next day. I paid the rider in cash.&rdquo;
          <cite>Rafiq, Uttara, Dhaka</cite>
        </figure>
      </div>
    </aside>
  );
}

export function AuthShell({ panel, children }: { panel: PanelVariant; children: React.ReactNode }) {
  return (
    <div className="au-shell">
      <div className="au-main">{children}</div>
      <AuthPanel variant={panel} />
    </div>
  );
}

export function AuthLockup() {
  return <Link href="/" aria-label="Freya Trading home" className="inline-flex"><Logo size="md" /></Link>;
}

/** Official multi-colour Google G. Phase 1: shows a "coming soon" toast so the layout is final. */
export function GoogleButton({ label = "Continue with Google" }: { label?: string }) {
  return (
    <Button block className="au-google" onClick={() => useToast.getState().push("Google sign in is coming soon")}>
      <svg width="20" height="20" viewBox="0 0 48 48" aria-hidden="true">
        <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.5 5.4 2.6 13.2l7.9 6.1C12.4 13.6 17.7 9.5 24 9.5z" />
        <path fill="#4285F4" d="M46.5 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6 3-2.3 5.5-4.8 7.2l7.5 5.8c4.4-4.1 7.1-10.1 7.1-17.5z" />
        <path fill="#FBBC05" d="M10.5 28.7c-.5-1.5-.8-3-.8-4.7s.3-3.2.8-4.7l-7.9-6.1C.9 16.4 0 20.1 0 24s.9 7.6 2.6 10.8l7.9-6.1z" />
        <path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.5-5.8c-2.1 1.4-4.8 2.3-8.4 2.3-6.3 0-11.6-4.1-13.5-9.8l-7.9 6.1C6.5 42.6 14.6 48 24 48z" />
      </svg>
      {label}
    </Button>
  );
}
