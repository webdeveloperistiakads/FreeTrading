"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import { ArrowCounterClockwise, ArrowSquareOut, Question, Star, Bank, Coins, IdentificationCard, ListDashes, Package, SealCheck, SignOut, SquaresFour, Stack, Storefront, Tag, Users, Wallet, WarningCircle, type Icon } from "@phosphor-icons/react";
import { useSiteInfo } from "@/components/site-info";
import { LogoMark } from "@/components/brand/Logo";
import { ThemeSwitch } from "@/components/theme/ThemeSwitch";
import { Button, ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/primitives";
import { fetchSellerStats, fetchShop, type Shop } from "@/lib/api/seller";
import { ApiError } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/AuthProvider";
import { getSession } from "@/lib/auth/api";
import { useAuthStore } from "@/lib/auth/store";
import type { User } from "@/lib/auth/types";
import { cn } from "@/lib/utils";
import { HeadExtra } from "./parts";
import { ErrorState, Loading } from "./ui";

interface ShopState {
  shop: Shop;
  setShop: (shop: Shop) => void;
  reload: () => Promise<void>;
  /** Reads the count of new orders again, after an order changed. */
  refreshCounts: () => void;
}
const ShopContext = createContext<ShopState | null>(null);

/** The shop of the logged in person. Only inside the Seller Center pages. */
export function useShop(): ShopState {
  const value = useContext(ShopContext);
  if (!value) throw new Error("useShop is only for Seller Center pages");
  return value;
}

type Need = "owner" | "products" | "orders" | "money" | null;
interface NavItem {
  href: string;
  label: string;
  icon: Icon;
  need: Need;
}
const MAIN: NavItem[] = [
  { href: "/seller", label: "Dashboard", icon: SquaresFour, need: null },
  { href: "/seller/orders", label: "Orders", icon: Package, need: "orders" },
  { href: "/seller/products", label: "Products", icon: Tag, need: "products" },
  { href: "/seller/payouts", label: "Payouts", icon: Wallet, need: "money" },
  { href: "/seller/returns", label: "Returns", icon: ArrowCounterClockwise, need: "orders" },
];
const MORE: NavItem[] = [
  { href: "/seller/inventory", label: "Inventory", icon: Stack, need: "products" },
  { href: "/seller/reviews", label: "Reviews", icon: Star, need: "products" },
  { href: "/seller/questions", label: "Questions", icon: Question, need: "products" },
  { href: "/seller/shop", label: "Shop profile", icon: Storefront, need: null },
  { href: "/seller/kyc", label: "Documents", icon: IdentificationCard, need: "owner" },
  { href: "/seller/balance", label: "Balance", icon: Coins, need: "money" },
  { href: "/seller/ledger", label: "Ledger", icon: ListDashes, need: "money" },
  { href: "/seller/payout-accounts", label: "Payout accounts", icon: Bank, need: "money" },
  { href: "/seller/my-plan", label: "Plan", icon: SealCheck, need: null },
  { href: "/seller/team", label: "Team", icon: Users, need: "owner" },
];
const NAV = [...MAIN, ...MORE];

export const allowed = (shop: Shop, need: Need) => need === null || shop.my_role === "owner" || (need !== "owner" && Boolean(shop.my_permissions[need]));

const SHOP_STATE: Record<Shop["status"], string> = { active: "Verified", pending_kyc: "Not verified yet", in_review: "Being checked", rejected: "Not approved", suspended: "Suspended" };

const LINK = "flex min-h-11 shrink-0 items-center gap-2.5 whitespace-nowrap rounded-lg px-3 text-sm font-medium hover:bg-page";

function NavLink({ item, current, count }: { item: NavItem; current: boolean; count?: number }) {
  return (
    <Link href={item.href} aria-current={current ? "page" : undefined} className={cn(LINK, current && "bg-brand-soft font-semibold text-brand")}>
      <item.icon size="1.25rem" weight={current ? "fill" : "regular"} aria-hidden="true" />
      {item.label}
      {Boolean(count) && (
        <span className="ml-auto rounded-full bg-brand px-2 py-0.5 text-xs font-bold text-white">
          {count}
          <span className="sr-only"> new</span>
        </span>
      )}
    </Link>
  );
}

/** The left rail (a scrollable bar of links on phones): brand mark, pages, the shop card. */
export function SellerRail({ shop, path, newOrders, onSignOut }: { shop: Shop; path: string; newOrders: number; onSignOut: () => void }) {
  const { plans_enabled: plansOn } = useSiteInfo();
  const more = MORE.filter((n) => allowed(shop, n.need) && (plansOn || n.href !== "/seller/my-plan"));
  const is = (href: string) => path === href || (href !== "/seller" && path.startsWith(`${href}/`));
  const verified = shop.status === "active";
  return (
    <aside className="min-w-0 border-b border-line bg-surface lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:gap-4 lg:border-b-0 lg:border-r lg:p-4">
      <Link href="/seller" className="flex min-h-11 items-center gap-2.5 px-4 pt-2 lg:px-2 lg:pt-0">
        <LogoMark size="2rem" />
        <b className="text-[1rem]"><span className="text-brand">Freya</span> Seller Center</b>
      </Link>
      <nav aria-label="Seller Center" className="no-scrollbar flex gap-1 overflow-x-auto p-2 lg:min-h-0 lg:flex-1 lg:flex-col lg:overflow-y-auto lg:overflow-x-hidden lg:p-0">
        {MAIN.filter((n) => allowed(shop, n.need)).map((n) => <NavLink key={n.href} item={n} current={is(n.href)} count={n.href === "/seller/orders" ? newOrders : undefined} />)}
        <p className="hidden px-3 pb-1 pt-4 text-xs font-semibold text-muted lg:block">More</p>
        {more.map((n) => <NavLink key={n.href} item={n} current={is(n.href)} />)}
        <Link href="/" className={cn(LINK, "lg:hidden")}><ArrowSquareOut size="1.25rem" aria-hidden="true" />View store</Link>
        <button type="button" onClick={onSignOut} className={cn(LINK, "lg:hidden")}><SignOut size="1.25rem" aria-hidden="true" />Sign out</button>
      </nav>
      <div data-shop-card className="hidden shrink-0 rounded-card border border-line bg-page p-3 lg:block">
        <p className="break-words text-sm font-bold">{shop.shop_name}</p>
        <p className={cn("mt-1 inline-flex items-center gap-1 text-xs font-semibold", verified ? "text-success" : "text-warning")}>
          {verified ? <SealCheck size="1rem" weight="fill" aria-hidden="true" /> : <WarningCircle size="1rem" weight="fill" aria-hidden="true" />}
          {SHOP_STATE[shop.status]}
        </p>
        <div className="mt-2 flex flex-col">
          <Link href="/" className="flex min-h-11 items-center gap-2 text-sm text-muted hover:text-ink"><ArrowSquareOut size="1rem" aria-hidden="true" />View store</Link>
          <button type="button" onClick={onSignOut} className="flex min-h-11 items-center gap-2 text-sm text-muted hover:text-ink"><SignOut size="1rem" aria-hidden="true" />Sign out</button>
        </div>
      </div>
    </aside>
  );
}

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
  const [newOrders, setNewOrders] = useState(0);
  const [countTick, setCountTick] = useState(0);
  const refreshCounts = useCallback(() => setCountTick((n) => n + 1), []);
  const seesOrders = shop !== null && allowed(shop, "orders");

  // The number beside "Orders". A failed read keeps the last number: the pages themselves show errors.
  useEffect(() => {
    if (!seesOrders) return;
    let live = true;
    void fetchSellerStats().then((stats) => live && setNewOrders(stats.pending_to_confirm), () => undefined);
    return () => {
      live = false;
    };
  }, [seesOrders, path, countTick]);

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
  const ready = state === "ready" && shop !== null && !registering;
  const signOut = () => void logout().then(() => router.push("/seller/login"));
  let body: React.ReactNode = <Loading tiles={4} />;
  if (state === "error") body = <ErrorState message={message} onRetry={() => void reload()} />;
  else if (state === "none" && registering) body = <ShopContext.Provider value={{ shop: null as unknown as Shop, setShop: (s) => { setShop(s); setState("ready"); }, reload, refreshCounts }}>{children}</ShopContext.Provider>;
  else if (ready) {
    body = (
      <ShopContext.Provider value={{ shop, setShop, reload, refreshCounts }}>
        <Banner shop={shop} />
        {current && !allowed(shop, current.need) ? <EmptyState title="Not allowed" body="Your shop account cannot open this page. Ask the shop owner." /> : children}
      </ShopContext.Provider>
    );
  }

  return (
    <div className={cn("min-h-screen bg-page", ready && "lg:grid lg:grid-cols-[15rem_minmax(0,1fr)] lg:items-start")}>
      {ready ? (
        <SellerRail shop={shop} path={path} newOrders={newOrders} onSignOut={signOut} />
      ) : (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-surface px-4 py-2">
          <Link href="/seller" className="flex min-h-11 items-center gap-2.5"><LogoMark size="2rem" /><b className="text-[1rem]"><span className="text-brand">Freya</span> Seller Center</b></Link>
          <div className="flex items-center gap-3">
            <ThemeSwitch className="sc-switch" />
            {user && <Button variant="ghost" onClick={signOut}><SignOut size="1rem" aria-hidden="true" />Sign out</Button>}
          </div>
        </header>
      )}
      <main id="main" className="sc-main mx-auto w-full min-w-0 max-w-[80rem] space-y-6 p-4 lg:p-6">
        <HeadExtra.Provider value={ready ? <ThemeSwitch className="sc-switch" /> : null}>{body}</HeadExtra.Provider>
      </main>
    </div>
  );
}
