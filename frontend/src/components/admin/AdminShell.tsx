"use client";

import { createContext, useContext, useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Link } from "@/lib/view-transitions";
import {
  ChartBar, ClipboardText, Coins, Files, FolderSimple, Gauge, Images, ListMagnifyingGlass, Package, Receipt, SealCheck, SignOut,
  Storefront, Tag, Ticket, Users,
} from "@phosphor-icons/react";
import { LogoMark } from "@/components/brand/Logo";
import { ThemeSwitch } from "@/components/theme/ThemeSwitch";
import { Button } from "@/components/ui/button";
import { EmptyState, Skeleton } from "@/components/ui/primitives";
import { ADMIN_PATH, adminLink } from "@/config/admin";
import { useAuth } from "@/lib/auth/AuthProvider";
import { cn } from "@/lib/utils";

const StaffContext = createContext<{ isAdmin: boolean }>({ isAdmin: false });
/** Support accounts read; only admins change things. The server checks this too. */
export const useStaff = () => useContext(StaffContext);

type Item = { page: string; label: string; icon: typeof Gauge; support?: boolean };
export const NAV: { group: string; items: Item[] }[] = [
  { group: "Overview", items: [{ page: "", label: "Dashboard", icon: Gauge }, { page: "reports", label: "Reports", icon: ChartBar }] },
  { group: "Sales", items: [{ page: "orders", label: "Orders", icon: Package, support: true }, { page: "refunds", label: "Refunds", icon: Receipt, support: true }, { page: "users", label: "Users", icon: Users, support: true }] },
  { group: "Catalogue", items: [{ page: "products", label: "Products", icon: Tag }, { page: "categories", label: "Categories and brands", icon: FolderSimple }] },
  { group: "Sellers", items: [{ page: "sellers", label: "Sellers", icon: Storefront }, { page: "plans", label: "Plans", icon: SealCheck }, { page: "payouts", label: "Payouts", icon: Coins }] },
  { group: "Growth", items: [{ page: "vouchers", label: "Vouchers and flash sales", icon: Ticket }, { page: "banners", label: "Banners and homepage", icon: Images }, { page: "pages", label: "Footer pages", icon: Files }] },
  { group: "System", items: [{ page: "audit", label: "Audit log", icon: ListMagnifyingGlass }] },
];

/** Frame of the staff panel: only admin and support get past it. */
export function AdminShell({ page, children }: { page: string; children: React.ReactNode }) {
  const { user, status, logout } = useAuth();
  const router = useRouter();
  const path = usePathname();
  const isAdmin = Boolean(user?.roles?.includes("admin"));
  const isSupport = Boolean(user?.roles?.includes("support"));

  useEffect(() => {
    if (status === "guest") router.replace(`${adminLink("login")}?next=${encodeURIComponent(path)}`);
  }, [status, router, path]);
  // support lands on the first page it may read
  useEffect(() => {
    if (status === "authed" && !isAdmin && isSupport && page === "") router.replace(adminLink("orders"));
  }, [status, isAdmin, isSupport, page, router]);

  const allowed = NAV.flatMap((g) => g.items).filter((i) => isAdmin || (isSupport && i.support));
  const signOut = () => void logout().then(() => router.push(adminLink("login")));

  if (status !== "authed") return <div className="mx-auto max-w-xl space-y-4 p-8"><Skeleton className="h-10 w-56" /><Skeleton className="h-64" /></div>;
  if (!isAdmin && !isSupport) {
    return (
      <div className="grid min-h-screen place-items-center p-6">
        <EmptyState title="Staff only" body="This account cannot open the admin panel." action={<Button onClick={signOut}>Sign out</Button>} />
      </div>
    );
  }

  return (
    <StaffContext.Provider value={{ isAdmin }}>
      <div className="min-h-screen bg-page lg:grid lg:grid-cols-[15.5rem_minmax(0,1fr)]">
        <aside className="border-line bg-surface lg:sticky lg:top-0 lg:h-screen lg:overflow-y-auto lg:border-r">
          <div className="flex items-center gap-2.5 p-4">
            <LogoMark size="2.25rem" />
            <div className="leading-tight"><b className="block text-[0.95rem]">Freya Trading</b><span className="text-xs text-muted">Admin panel</span></div>
          </div>
          <nav aria-label="Admin" className="no-scrollbar flex gap-1 overflow-x-auto px-3 pb-3 lg:block">
            {NAV.map((g) => {
              const items = g.items.filter((i) => allowed.includes(i));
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
            <span className="text-sm"><b>{user?.name}</b> <span className="text-muted">· {isAdmin ? "Admin" : "Support (read only)"}</span></span>
            <Button variant="ghost" size="sm" onClick={signOut}><SignOut size="1rem" aria-hidden="true" />Sign out</Button>
          </header>
          <main id="main" className="space-y-6 p-4 lg:p-6">
            {allowed.some((i) => i.page === page) ? children : path === ADMIN_PATH ? null : <EmptyState title="Not allowed" body="Your account cannot open this page." />}
          </main>
        </div>
      </div>
    </StaffContext.Provider>
  );
}
