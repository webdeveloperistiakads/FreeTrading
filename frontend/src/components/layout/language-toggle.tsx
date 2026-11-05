'use client';

import { usePathname, useRouter } from 'next/navigation';
import { COOKIE_MAX_AGE_SECONDS, LOCALE_COOKIE } from '@/lib/constants';
import { cn, localePath } from '@/lib/utils';
import type { Locale } from '@/types/api';

interface LanguageToggleProps {
  locale: Locale;
  labels: { en: string; bn: string; switchToEn: string; switchToBn: string };
}

const BN_PREFIX = /^\/bn(?=\/|$)/;

export function LanguageToggle({ locale, labels }: LanguageToggleProps) {
  const pathname = usePathname();
  const router = useRouter();
  const target: Locale = locale === 'bn' ? 'en' : 'bn';

  const onClick = () => {
    document.cookie = `${LOCALE_COOKIE}=${target}; path=/; max-age=${COOKIE_MAX_AGE_SECONDS}; samesite=lax`;
    const path = pathname.replace(BN_PREFIX, '') || '/';
    router.push(`${localePath(target, path)}${window.location.search}`);
  };

  return (
    <button
      type="button"
      onClick={onClick}
      lang={target}
      className={cn(
        'grid h-11 min-w-11 place-items-center rounded px-1.5 text-body-sm font-semibold text-text hover:bg-surface-2 lg:h-9',
        target === 'bn' && 'lang-label-bn',
      )}
    >
      {target === 'bn' ? labels.bn : labels.en}
      <span className="sr-only">{target === 'bn' ? labels.switchToBn : labels.switchToEn}</span>
    </button>
  );
}

