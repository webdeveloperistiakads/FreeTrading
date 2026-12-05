"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import {
  ArrowCounterClockwise, ChartBar, ChatText, ClipboardText, Coins, Files, FolderSimple, Gauge, Headset, Images, ListMagnifyingGlass, Package, Prescription, Receipt,
  SealCheck, SignOut, Star, Storefront, Tag, Ticket, Users, CreditCard, WarningCircle,
} from "@phosphor-icons/react";
import { LogoMark } from "@/components/brand/Logo";
import { ThemeSwitch } from "@/components/theme/ThemeSwitch";
import { Button } from "@/components/ui/button";
import { EmptyState, Skeleton } from "@/components/ui/primitives";
import { adminBase, adminLink } from "@/config/admin";
import { useSiteInfo } from "@/components/site-info";
import { ApiError } from "@/lib/api/client";
import { staffMe, staffSignOut, type StaffMe } from "@/lib/api/staff";
import { cn } from "@/lib/utils";
import { StepUpPrompt } from "./StepUp";

const StaffContext = createContext<{ isAdmin: boolean; id: string | null }>({ isAdmin: false, id: null });
/** Support reads (and works on tickets), pharmacists check prescriptions, admins change everything.
 * The server checks all of this too. */
export const useStaff = () => useContext(StaffContext);

type Item = { page: string; label: string; icon: typeof Gauge; support?: boolean; pharmacist?: boolean };
export const NAV: { group: string; items: Item[] }[] = [
  { group: "Overview", items: [{ page: "", label: "Dashboard", icon: Gauge }, { page: "reports", label: "Reports", icon: ChartBar }] },
  { group: "Sales", items: [{ page: "orders", label: "Orders", icon: Package, support: true }, { page: "refunds", label: "Refunds", icon: Receipt, support: true }, { page: "payments", label: "Online payments", icon: CreditCard }, { page: "payment-problems", label: "Payment problems", icon: WarningCircle }, { page: "users", label: "Users", icon: Users, support: true }] },
  { group: "Care", items: [{ page: "prescriptions", label: "Prescriptions", icon: Prescription, pharmacist: true }, { page: "returns", label: "Returns", icon: ArrowCounterClockwise }, { page: "reviews", label: "Reviews", icon: Star, support: true }, { page: "tickets", label: "Support tickets", icon: Headset, support: true }] },
  { group: "Catalogue", items: [{ page: "products", label: "Products", icon: Tag }, { page: "categories", label: "Categories and brands", icon: FolderSimple }] },
  { group: "Sellers", items: [{ page: "sellers", label: "Sellers", icon: Storefront }, { page: "plans", label: "Plans", icon: SealCheck }, { page: "payouts", label: "Payouts", icon: Coins }] },
  { group: "Growth", items: [{ page: "vouchers", label: "Vouchers and flash sales", icon: Ticket }, { page: "banners", label: "Banners and homepage", icon: Images }, { page: "pages", label: "Footer pages", icon: Files }] },
  { group: "System", items: [{ page: "audit", label: "Audit log", icon: ListMagnifyingGlass }, { page: "sms", label: "SMS log", icon: ChatText }] },
];

/** Frame of the staff panel: only admin, support and pharmacists get past it. */
export function AdminShell({ page, children }: { page: string; children: React.ReactNode }) {
  // null: still asking the server; "none": not signed in as staff
  const [me, setMe] = useState<StaffMe | "none" | "error" | null>(null);
  const router = useRouter();
  const path = usePathname();
  const { plans_enabled: plansOn } = useSiteInfo();
  const user = typeof me === "object" ? me : null;
  const isAdmin = user?.role === "owner" || user?.role === "co_admin";
  const isSupport = user?.role === "support";
  const isPharmacist = user?.role === "pharmacist";

  useEffect(() => {
    let alive = true;
    staffMe()
      .then((found) => { if (alive) setMe(found); })
      .catch((x: unknown) => {
        // no staff session: to this website the staff addresses are then simply not there (404)
        const out = x instanceof ApiError && (x.status === 401 || x.status === 404);
        if (alive) setMe(out ? "none" : "error");
      });
    return () => { alive = false; };
  }, [path]);
  useEffect(() => {
    // the sign-in page is the panel's own address; never reload it from itself
    if (me === "none" && path !== adminBase()) location.assign(adminBase());
  }, [me, path]);
  // support and pharmacists land on the first page they may open
  const home = isSupport ? "orders" : "prescriptions";
  useEffect(() => {
    if (!isAdmin && (isSupport || isPharmacist) && page === "") router.replace(adminLink(home));
  }, [isAdmin, isSupport, isPharmacist, home, page, router]);

  const allowed = NAV.flatMap((g) => g.items).filter((i) => isAdmin || (isSupport && i.support) || (isPharmacist && i.pharmacist));
  const signOut = () => void staffSignOut().catch(() => null).then(() => location.assign(adminBase()));

  if (me === "error" || (me === "none" && path === adminBase())) {
    return (
      <div className="grid min-h-screen place-items-center p-6">
        <EmptyState title="The admin panel could not be reached" body="Check the connection and reload the page." action={<Button onClick={() => location.reload()}>Reload</Button>} />
      </div>
    );
  }
  if (!user) return <div className="mx-auto max-w-xl space-y-4 p-8"><Skeleton className="h-10 w-56" /><Skeleton className="h-64" /></div>;
  if (!isAdmin && !isSupport && !isPharmacist) {
    return (
      <div className="grid min-h-screen place-items-center p-6">
        <EmptyState title="Staff only" body="This account cannot open the admin panel." action={<Button onClick={signOut}>Sign out</Button>} />
      </div>
    );
  }

  return (
    <StaffContext.Provider value={{ isAdmin, id: user.id }}>
      <StepUpPrompt />
      <div className="min-h-screen bg-page lg:grid lg:grid-cols-[15.5rem_minmax(0,1fr)]">
        <aside className="border-line bg-surface lg:sticky lg:top-0 lg:h-screen lg:overflow-y-auto lg:border-r">
          <div className="flex items-center gap-2.5 p-4">
            <LogoMark size="2.25rem" />
            <div className="leading-tight"><b className="block text-[0.95rem]">Freya Trading</b><span className="text-xs text-muted">Admin panel</span></div>
          </div>
          <nav aria-label="Admin" className="no-scrollbar flex gap-1 overflow-x-auto px-3 pb-3 lg:block">
            {NAV.map((g) => {
              // there is nothing to manage on the plans page while plans are off
              const items = g.items.filter((i) => allowed.includes(i) && (plansOn || i.page !== "plans"));
              if (items.length === 0) return null;
              return (
                <div key={g.group} className="flex gap-1 lg:block">
                  <p className="hidden px-3 pb-1 pt-4 text-[0.68rem] font-semibold uppercase tracking-wider text-muted lg:block">{g.group}</p>
                  {items.map((i) => (
                    <Link key={i.page} href={adminLink(i.page)} aria-current={page === i.page ? "page" : undefined}
                      className={cn("flex items-center gap-2.5 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium hover:bg-page", page === i.page && "bg-brand-soft font-semibold text-brand")}>
                      <i.icon size="1.05rem" aria-hidden="true" />{i.label}
                    </Link>
                  ))}
                </div>
              );
            })}
          </nav>
        </aside>
        <div className="min-w-0">
          <header className="flex flex-wrap items-center justify-end gap-3 border-b border-line bg-surface px-4 py-2.5 lg:px-6">
            <ClipboardText size="1.1rem" className="text-muted" aria-hidden="true" />
            <span className="mr-auto text-xs text-muted">Every change is written to the audit log.</span>
            <ThemeSwitch />
            <span className="text-sm"><b>{user.name}</b> <span className="text-muted">· {isAdmin ? "Admin" : isSupport ? "Support" : "Pharmacist"}</span></span>
            <Button variant="ghost" size="sm" onClick={signOut}><SignOut size="1rem" aria-hidden="true" />Sign out</Button>
          </header>
          <main id="main" className="space-y-6 p-4 lg:p-6">
            {allowed.some((i) => i.page === page) ? children : path === adminBase() ? null : <EmptyState title="Not allowed" body="Your account cannot open this page." />}
          </main>
        </div>
      </div>
    </StaffContext.Provider>
  );
}
