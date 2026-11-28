"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import { ArrowCounterClockwise, Question, Star, Bank, ChartBar, Coins, IdentificationCard, ListDashes, Package, SealCheck, SignOut, Stack, Storefront, Tag, Users, Wallet, WarningCircle } from "@phosphor-icons/react";
import { LogoMark } from "@/components/brand/Logo";
import { Button, ButtonLink } from "@/components/ui/button";
import { EmptyState, Skeleton } from "@/components/ui/primitives";
import { fetchShop, type Shop } from "@/lib/api/seller";
import { ApiError } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/AuthProvider";
import { getSession } from "@/lib/auth/api";
import { useAuthStore } from "@/lib/auth/store";
import type { User } from "@/lib/auth/types";
import { cn } from "@/lib/utils";

interface ShopState {
  shop: Shop;
  setShop: (shop: Shop) => void;
  reload: () => Promise<void>;
}
const ShopContext = createContext<ShopState | null>(null);

/** The shop of the logged in person. Only inside the Seller Center pages. */
export function useShop(): ShopState {
  const value = useContext(ShopContext);
  if (!value) throw new Error("useShop is only for Seller Center pages");
  return value;
}

type Need = "owner" | "products" | "orders" | "money" | null;
const NAV: { href: string; label: string; icon: typeof ChartBar; need: Need }[] = [
  { href: "/seller", label: "Dashboard", icon: ChartBar, need: null },
  { href: "/seller/orders", label: "Orders", icon: Package, need: "orders" },
  { href: "/seller/products", label: "Products", icon: Tag, need: "products" },
  { href: "/seller/inventory", label: "Inventory", icon: Stack, need: "products" },
  { href: "/seller/returns", label: "Returns", icon: ArrowCounterClockwise, need: "orders" },
  { href: "/seller/reviews", label: "Reviews", icon: Star, need: "products" },
  { href: "/seller/questions", label: "Questions", icon: Question, need: "products" },
  { href: "/seller/shop", label: "Shop profile", icon: Storefront, need: null },
  { href: "/seller/kyc", label: "Documents", icon: IdentificationCard, need: "owner" },
  { href: "/seller/balance", label: "Balance", icon: Wallet, need: "money" },
  { href: "/seller/ledger", label: "Ledger", icon: ListDashes, need: "money" },
  { href: "/seller/payouts", label: "Payouts", icon: Coins, need: "money" },
  { href: "/seller/payout-accounts", label: "Payout accounts", icon: Bank, need: "money" },
  { href: "/seller/my-plan", label: "Plan", icon: SealCheck, need: null },
  { href: "/seller/team", label: "Team", icon: Users, need: "owner" },
];

export const allowed = (shop: Shop, need: Need) => need === null || shop.my_role === "owner" || (need !== "owner" && Boolean(shop.my_permissions[need]));

function Banner({ shop }: { shop: Shop }) {
  if (shop.status === "active") return null;
  const text = {
    pending_kyc: "Your shop is not approved yet. Send your documents so we can check them. You can prepare draft products meanwhile.",
    in_review: "We are checking your documents. You can publish products once your shop is approved.",
    rejected: `Your documents were not approved. ${shop.rejection_reason ?? ""} Fix them and send again.`,
    suspended: `Your shop is suspended. ${shop.rejection_reason ?? ""} Contact Freya support.`,
  }[shop.status];
  return (
    <div role="status" className="flex flex-wrap items-center gap-3 rounded-card border border-brand/40 bg-brand-soft p-4 text-sm">
      <WarningCircle size="1.25rem" weight="duotone" className="text-brand" aria-hidden="true" />
      <p className="min-w-0 flex-1">{text}</p>
      {shop.my_role === "owner" && (shop.status === "pending_kyc" || shop.status === "rejected") && <ButtonLink href="/seller/kyc" size="sm">Send documents</ButtonLink>}
    </div>
  );
}

const isSeller = (user: User | null) => Boolean(user?.roles?.some((r) => r === "seller_owner" || r === "seller_staff"));

/** Frame of the Seller Center: loads the shop, sends people without one to registration, shows the menu. */
export function SellerShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const { user, status, logout } = useAuth();
  const [shop, setShop] = useState<Shop | null>(null);
  const [state, setState] = useState<"loading" | "none" | "ready" | "error">("loading");
  const [message, setMessage] = useState("");
  const registering = path === "/seller/register";

  const reload = useCallback(async () => {
    try {
      // Someone without a seller role has no shop: do not ask for it. The role may be new, so look again first.
      if (!isSeller(useAuthStore.getState().user)) {
        const fresh = await getSession();
        if (fresh) useAuthStore.getState().setUser(fresh);
        if (!isSeller(fresh)) {
          setShop(null);
          setState("none");
          return;
        }
      }
      setShop(await fetchShop());
      setState("ready");
    } catch (error) {
      if (error instanceof ApiError && error.code === "not_a_seller") {
        setShop(null);
        setState("none");
      } else {
        setMessage((error as Error).message);
        setState("error");
      }
    }
  }, []);

  useEffect(() => {
    if (status === "authed") void reload();
    if (status === "guest") router.replace(registering ? "/signup?next=/seller/register" : `/seller/login?next=${encodeURIComponent(path)}`);
  }, [status, user?.id, reload, router, registering, path]);
  useEffect(() => {
    if (state === "none" && !registering) router.replace("/seller/register");
    // a shop owner who still has to send documents goes straight to them (also right after registering)
    if (state === "ready" && registering && shop) router.replace(shop.my_role === "owner" && shop.status === "pending_kyc" ? "/seller/kyc" : "/seller");
  }, [state, registering, shop, router]);

  const current = NAV.find((n) => path === n.href || (n.href !== "/seller" && path.startsWith(`${n.href}/`)));
  let body: React.ReactNode = <div className="space-y-4"><Skeleton className="h-10 w-64" /><Skeleton className="h-64" /></div>;
  if (state === "error") body = <EmptyState title="We could not load your shop" body={message} action={<Button onClick={() => void reload()}>Try again</Button>} />;
  else if (state === "none" && registering) body = <ShopContext.Provider value={{ shop: null as unknown as Shop, setShop: (s) => { setShop(s); setState("ready"); }, reload }}>{children}</ShopContext.Provider>;
  else if (state === "ready" && shop && !registering) {
    body = (
      <ShopContext.Provider value={{ shop, setShop, reload }}>
        <Banner shop={shop} />
        {current && !allowed(shop, current.need) ? <EmptyState title="Not allowed" body="Your shop account cannot open this page. Ask the shop owner." /> : children}
      </ShopContext.Provider>
    );
  }

  return (
    <div className="min-h-screen bg-page">
      <header className="flex items-center justify-between gap-3 border-b border-line bg-surface px-4 py-3 lg:px-6">
        <Link href="/seller" className="flex items-center gap-2.5"><LogoMark size="1.875rem" /><b className="text-[1rem]"><span className="text-brand">Freya</span> Seller Center</b></Link>
        <div className="flex items-center gap-3 text-sm">
          {shop && <span className="hidden font-semibold sm:inline">{shop.shop_name}</span>}
          <Link href="/" className="text-muted hover:text-ink">View store</Link>
          {user && <Button variant="ghost" size="sm" onClick={() => void logout().then(() => router.push("/seller/login"))}><SignOut size="1rem" aria-hidden="true" />Sign out</Button>}
        </div>
      </header>
      <div className={cn("mx-auto grid max-w-[80rem] items-start gap-6 p-4 lg:p-6", state === "ready" && !registering && "lg:grid-cols-[14rem_minmax(0,1fr)]")}>
        {state === "ready" && shop && !registering && (
          <nav aria-label="Seller Center" className="no-scrollbar flex gap-1 overflow-x-auto rounded-card border border-line bg-surface p-2 lg:flex-col">
            {NAV.filter((n) => allowed(shop, n.need)).map((n) => (
              <Link key={n.href} href={n.href} aria-current={current?.href === n.href ? "page" : undefined} className={cn("flex items-center gap-2.5 whitespace-nowrap rounded-lg px-3 py-2.5 text-sm font-medium hover:bg-page", current?.href === n.href && "bg-brand-soft font-semibold text-brand")}>
                <n.icon size="1.125rem" aria-hidden="true" />{n.label}
              </Link>
            ))}
          </nav>
        )}
        <main id="main" className="min-w-0 space-y-6">{body}</main>
      </div>
    </div>
  );
}
