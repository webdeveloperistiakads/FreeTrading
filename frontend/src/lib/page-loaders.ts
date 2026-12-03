/** The 14 page loaders: which path shows which one, with its label and caption. Used by the inline head script, the host and the component. */
export type LoaderVariant = "help" | "howto" | "track" | "returns" | "contact" | "about" | "terms" | "privacy" | "refund" | "ship" | "sell" | "login" | "plans" | "spolicy";

export const loaders: Record<LoaderVariant, { path: string; name: string; caption: string }> = {
  help: { path: "/help", name: "Help centre", caption: "How can we help?" },
  howto: { path: "/how-to-buy", name: "How to buy", caption: "Finding your guide…" },
  track: { path: "/track-order", name: "Track order", caption: "Locating your parcel…" },
  returns: { path: "/returns", name: "Returns", caption: "Opening returns…" },
  contact: { path: "/contact", name: "Contact", caption: "Connecting you…" },
  about: { path: "/about", name: "About us", caption: "Our story…" },
  terms: { path: "/terms", name: "Terms", caption: "Loading terms…" },
  privacy: { path: "/privacy", name: "Privacy", caption: "Securing your data…" },
  refund: { path: "/refund-policy", name: "Refund policy", caption: "Loading refund policy…" },
  ship: { path: "/shipping-policy", name: "Shipping policy", caption: "Loading shipping info…" },
  sell: { path: "/sell", name: "Sell with us", caption: "Opening your shop…" },
  login: { path: "/seller/login", name: "Seller Center", caption: "Verifying securely…" },
  plans: { path: "/seller/plans", name: "Pricing", caption: "Loading pricing…" },
  spolicy: { path: "/seller/policy", name: "Seller policy", caption: "Loading seller rules…" },
};

export const loaderKey = (v: LoaderVariant) => `freya_pl_${v}`;

const byPath = new Map(Object.entries(loaders).map(([v, c]) => [c.path, v as LoaderVariant]));
export const variantFor = (path: string): LoaderVariant | null => byPath.get(path.replace(/\/+$/, "") || "/") ?? null;

/** path -> variant map for the inline head script. */
export const loaderPathMap = Object.fromEntries(Object.entries(loaders).map(([v, c]) => [c.path, v]));
