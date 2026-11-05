import type { ReactNode } from 'react';
import { LocaleLink } from '@/components/ui/locale-link';

export function TextLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <LocaleLink
      href={href}
      className="inline-flex min-h-11 items-center text-body-sm font-semibold text-primary underline-offset-4 hover:underline"
    >
      {children}
    </LocaleLink>
  );
}

