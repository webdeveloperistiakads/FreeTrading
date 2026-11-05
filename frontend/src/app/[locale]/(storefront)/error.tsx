'use client';

import { useEffect } from 'react';
import { useParams } from 'next/navigation';
import { buttonClass } from '@/components/ui/button-class';
import bn from '@/i18n/messages/bn/errors.json';
import en from '@/i18n/messages/en/errors.json';

// Plain JSON instead of next-intl: this boundary ships in the page's first-load JS, so it must stay small.
export default function HomeError({ error, reset }: { error: Error; reset: () => void }) {
  const { locale } = useParams<{ locale: string }>();
  const copy = (locale === 'bn' ? bn : en).boundary;

  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="page-container grid min-h-[60vh] place-items-center py-12">
      <div className="max-w-md text-center">
        <h1 className="text-h1">{copy.title}</h1>
        <p className="mt-2 text-muted">{copy.body}</p>
        <button type="button" onClick={reset} className={`mt-6 ${buttonClass('primary', 'lg')}`}>
          {copy.retry}
        </button>
      </div>
    </div>
  );
}

