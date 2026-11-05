import type { ComponentProps } from 'react';
import Link from 'next/link';
import { useLocale } from 'next-intl';
import { localePath } from '@/lib/utils';
import type { Locale } from '@/types/api';

type LocaleLinkProps = Omit<ComponentProps<typeof Link>, 'href'> & { href: string };

/**
 * Link with the /bn prefix applied. Prefetch is off by default: a page of product cards would otherwise
 * spend a shopper's mobile data on routes they may never open.
 */
export function LocaleLink({ href, prefetch = false, ...props }: LocaleLinkProps) {
  const locale = useLocale() as Locale;
  return <Link href={localePath(locale, href)} prefetch={prefetch} {...props} />;
}

