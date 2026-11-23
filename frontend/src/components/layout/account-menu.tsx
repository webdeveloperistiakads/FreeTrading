"use client";

import { useEffect, useState } from "react";
import { Heart, MapPin, Moon, Package, Question, Receipt, SignOut, Sun } from "@/components/ui/icons";
import { Dropdown, DropdownItem, DropdownRow, DropdownSeparator } from "@/components/ui/dropdown";
import { useToast } from "@/components/ui/overlays";
import { getMyOrders, MOCK_USER } from "@/lib/api";
import { useWishlist } from "@/lib/stores";
import { useInvoices } from "@/store/orders";

type Theme = "deep" | "matte";

/** The current theme, kept in sync with <html data-theme> (the header toggle and this menu both change it). */
function useTheme(): Theme {
  const [theme, setTheme] = useState<Theme>("matte");
  useEffect(() => {
    const read = () => setTheme(document.documentElement.dataset.theme === "deep" ? "deep" : "matte");
    read();
    const mo = new MutationObserver(read);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => mo.disconnect();
  }, []);
  return theme;
}

const requestTheme = (theme: Theme, el?: Element | null) => {
  const r = el?.getBoundingClientRect();
  window.dispatchEvent(new CustomEvent("ft-theme-request", { detail: { theme, x: r ? r.left + r.width / 2 : undefined, y: r ? r.top + r.height / 2 : undefined } }));
};

/** The account menu in the header: profile block, shortcuts with counts, a theme switch that does not close the menu, sign out. */
export function AccountMenu() {
  const [mounted, setMounted] = useState(false);
  const [orders, setOrders] = useState<number | null>(null);
  const invoices = useInvoices((s) => s.invoices.length);
  const wish = useWishlist((s) => s.ids.length);
  const theme = useTheme();
  const push = useToast((s) => s.push);
  useEffect(() => {
    setMounted(true);
    void getMyOrders().then((o) => setOrders(o.length));
  }, []);
  const first = MOCK_USER.name.split(" ")[0];

  return (
    <Dropdown
      align="end"
      width={290}
      aria-label="Account menu"
      trigger={
        <button type="button" className="dd-trigger hidden h-10 items-center gap-2 whitespace-nowrap rounded-xl px-2 text-sm font-semibold hover:bg-black/5 sm:inline-flex" aria-label={`Account menu, ${MOCK_USER.name}`}>
          <span className="flex size-8 items-center justify-center rounded-full bg-strong text-xs font-bold text-white">{MOCK_USER.initials}</span>
          {first}
        </button>
      }
    >
      <DropdownRow className="dd-acc-h">
        <span className="dd-avatar">{MOCK_USER.initials}</span>
        <div>
          <b>{MOCK_USER.name}</b>
          <small>{MOCK_USER.phone}</small>
        </div>
        <span className="dd-tag-ok" style={{ marginLeft: "auto" }}>Verified</span>
      </DropdownRow>
      <DropdownSeparator />
      <DropdownItem href="/account/orders" icon={<Package size={16} />} label="My orders" meta={mounted && orders ? <span className="dd-badge">{orders}</span> : undefined} />
      <DropdownItem href="/account/invoices" icon={<Receipt size={16} />} label="Invoices" meta={mounted && invoices > 0 ? <span className="dd-badge dd-badge-soft">{invoices}</span> : undefined} />
      <DropdownItem href="/wishlist" icon={<Heart size={16} />} label="Wishlist" meta={mounted && wish > 0 ? String(wish) : undefined} />
      <DropdownItem href="/account/addresses" icon={<MapPin size={16} />} label="Addresses" />
      <DropdownSeparator />
      <DropdownItem
        icon={theme === "deep" ? <Moon size={16} /> : <Sun size={16} />}
        label="Theme"
        onSelect={(e) => {
          e.preventDefault(); // keyboard: Enter flips the theme and keeps the menu open
          requestTheme(theme === "deep" ? "matte" : "deep");
        }}
        meta={
          <span className="dd-seg" role="group" aria-label="Theme">
            {(["deep", "matte"] as const).map((t) => (
              <button
                key={t}
                type="button"
                tabIndex={-1}
                aria-pressed={theme === t}
                onClick={(e) => {
                  e.stopPropagation();
                  requestTheme(t, e.currentTarget);
                }}
              >
                {t === "deep" ? "Deep" : "Matte"}
              </button>
            ))}
          </span>
        }
      />
      <DropdownItem href="/help" icon={<Question size={16} />} label="Help centre" kbd="?" />
      <DropdownSeparator />
      <DropdownItem danger icon={<SignOut size={16} />} label="Sign out" onSelect={() => push("Signed out (preview only: real sign-in comes in Phase 2)")} />
    </Dropdown>
  );
}
