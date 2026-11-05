'use client';

import { useCallback, useRef, useState } from 'react';
import Link from 'next/link';
import { ChevronDown } from 'lucide-react';
import { useDismiss } from '@/hooks/use-dismiss';
import { cn, localePath } from '@/lib/utils';
import type { Locale, MenuNode } from '@/types/api';

interface MegaMenuProps {
  locale: Locale;
  label: string;
  nodes: (MenuNode & { allLabel: string; openLabel: string })[];
}

const HOVER_INTENT_MS = 120;

/**
 * Hover opens a panel for mouse users. Keyboard users get a disclosure button beside each department, so
 * Tab does not have to walk through every subcategory on the way past the bar.
 */
export function MegaMenu({ locale, label, nodes }: MegaMenuProps) {
  const [openSlug, setOpenSlug] = useState<string | null>(null);
  const container = useRef<HTMLElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const close = useCallback(() => {
    const toggle = container.current?.querySelector<HTMLElement>('[aria-expanded="true"]');
    toggle?.focus();
    setOpenSlug(null);
  }, []);
  useDismiss(container, openSlug !== null, close);

  const hover = (slug: string | null) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setOpenSlug(slug), HOVER_INTENT_MS);
  };

  const href = (slug: string) => localePath(locale, `/category/${slug}`);

  return (
    <nav ref={container} aria-label={label} className="relative border-t border-border" onMouseLeave={() => hover(null)}>
      <ul className="page-container flex h-11 items-center gap-1">
        {nodes.map((node) => {
          const open = openSlug === node.slug;
          return (
            <li key={node.slug} className="flex items-center" onMouseEnter={() => hover(node.slug)}>
              <Link
                href={href(node.slug)}
                prefetch={false}
                className={cn(
                  'rounded-sm py-1 ps-2 text-body-sm font-medium hover:text-primary',
                  open && 'text-primary',
                )}
              >
                {node.name}
              </Link>
              <button
                type="button"
                aria-label={node.openLabel}
                aria-expanded={open}
                aria-controls={`mega-${node.slug}`}
                onClick={() => setOpenSlug(open ? null : node.slug)}
                className="grid h-8 w-6 place-items-center rounded-sm text-muted hover:text-text"
              >
                <ChevronDown
                  aria-hidden
                  size={16}
                  strokeWidth={1.75}
                  className={cn('transition-transform duration-fast', open && 'rotate-180')}
                />
              </button>
              <div
                id={`mega-${node.slug}`}
                hidden={!open}
                className="absolute inset-x-0 top-full z-30 border-y border-border bg-surface shadow-2"
              >
                <div className="page-container py-4">
                  <Link href={href(node.slug)} prefetch={false} className="text-h3 hover:text-primary">
                    {node.allLabel}
                  </Link>
                  <ul className="mt-2 grid grid-cols-3 gap-x-6 xl:grid-cols-4">
                    {node.children.map((child) => (
                      <li key={child.slug}>
                        <Link
                          href={href(child.slug)}
                          prefetch={false}
                          className="flex min-h-11 items-center text-body-sm text-muted hover:text-text"
                        >
                          {child.name}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

