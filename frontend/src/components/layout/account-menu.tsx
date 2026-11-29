"use client";

import { useEffect, useState } from "react";
import { Package, Question, SignOut, UserCircle } from "@/components/ui/icons";
import { Dropdown, DropdownItem, DropdownRow, DropdownSeparator } from "@/components/ui/dropdown";
import { getMyOrders } from "@/lib/api";
import { useAuth } from "@/lib/auth/AuthProvider";
import { canShop } from "@/lib/stores";
import { AppearancePicker } from "@/components/theme/AppearancePicker";

/**
 * The account menu under the avatar: name and email, the Appearance picker (Light, Dark, Auto), My orders,
 * My account, Help centre, Sign out. On phones it is an avatar-only button and the picker becomes a 3-way switch.
 */
export function AccountMenu() {
  const [mounted, setMounted] = useState(false);
  const [orders, setOrders] = useState<number | null>(null);
  const { user, logout } = useAuth();
  const name = user?.name ?? "";
  const initials = name.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  const phone = user?.phone ? `+880 ${user.phone.slice(1, 5)} ${user.phone.slice(5)}` : "";
  useEffect(() => {
    setMounted(true);
    // a staff account without the customer role has no orders to ask for (the server would refuse)
    if (user?.id && canShop(user)) void getMyOrders().then((o) => setOrders(o.length));
  }, [user]);
  const first = name.split(" ")[0];

  return (
    <Dropdown
      align="end"
      width={310}
      aria-label="Account menu"
      trigger={
        <button type="button" className="dd-trigger inline-flex h-10 items-center gap-2 whitespace-nowrap rounded-xl px-1.5 text-sm font-semibold hover:bg-black/5 sm:px-2" aria-label={`Account menu, ${name}`}>
          <span className="flex size-8 items-center justify-center rounded-full bg-strong text-xs font-bold text-white">{initials}</span>
          <span className="max-sm:hidden">{first}</span>
        </button>
      }
    >
      <DropdownRow className="dd-acc-h">
        <span className="dd-avatar">{initials}</span>
        <div>
          <b>{name}</b>
          <small>{user?.email ?? phone}</small>
        </div>
      </DropdownRow>
      <DropdownSeparator />
      <DropdownRow>
        <div className="w-full py-1" onKeyDown={(e) => e.stopPropagation()}>
          <AppearancePicker />
        </div>
      </DropdownRow>
      <DropdownSeparator />
      <DropdownItem href="/account/orders" icon={<Package size="1rem" />} label="My orders" meta={mounted && orders ? <span className="dd-badge">{orders}</span> : undefined} />
      <DropdownItem href="/account/profile" icon={<UserCircle size="1rem" />} label="My account" />
      <DropdownItem href="/help" icon={<Question size="1rem" />} label="Help centre" kbd="?" />
      <DropdownSeparator />
      <DropdownItem danger icon={<SignOut size="1rem" />} label="Sign out" onSelect={() => void logout()} />
    </Dropdown>
  );
}
