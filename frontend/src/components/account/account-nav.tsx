"use client";

import { Link } from "@/lib/view-transitions";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const items = [
  ["My orders", "/account/orders"],
  ["Invoices", "/account/invoices"],
  ["Returns & refunds", "/account/returns"],
  ["Wishlist", "/wishlist"],
  ["My reviews", "/account/reviews"],
  ["My prescriptions", "/account/prescriptions"],
  ["Support tickets", "/account/support"],
  ["Addresses", "/account/addresses"],
  ["Vouchers", "/account/vouchers"],
  ["Profile & security", "/account/profile"],
  ["Sign out", "/coming-soon"],
] as const;

export function AccountNav() {
  const path = usePathname();
  return (
    <nav aria-label="Account" className="no-scrollbar flex gap-1 overflow-x-auto rounded-card border border-line bg-surface p-2 lg:flex-col lg:overflow-visible">
      {items.map(([label, href]) => (
        <Link key={label} href={href} aria-current={path === href ? "page" : undefined} className={cn("whitespace-nowrap rounded-lg px-3 py-2.5 text-sm font-medium hover:bg-page", path === href && "bg-brand-soft font-semibold text-brand")}>
          {label}
        </Link>
      ))}
    </nav>
  );
}
