'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Home, LayoutGrid, Package, ShoppingCart, User } from 'lucide-react';
import { cn, localePath } from '@/lib/utils';
import type { Locale } from '@/types/api';

const ICONS = { home: Home, categories: LayoutGrid, cart: ShoppingCart, orders: Package, account: User };

interface BottomNavLinkProps {
  href: string;
  icon: keyof typeof ICONS;
  label: string;
  locale: Locale;
}

export function BottomNavLink({ href, icon, label, locale }: BottomNavLinkProps) {
  const pathname = usePathname();
  const target = localePath(locale, href);
  const active = pathname === target;
  const Icon = ICONS[icon];

  return (
    <li>
      <Link
        href={target}
        prefetch={false}
        aria-current={active ? 'page' : undefined}
        className={cn(
          'flex h-14 flex-col items-center justify-center gap-0.5 text-caption',
          active ? 'text-primary' : 'text-muted',
        )}
      >
        <Icon aria-hidden size={20} strokeWidth={1.75} />
        {label}
      </Link>
    </li>
  );
}

