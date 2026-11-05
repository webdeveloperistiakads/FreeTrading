'use client';

import { useEffect } from 'react';
import en from '@/i18n/messages/en/errors.json';
import '@/styles/globals.css';

// Replaces the root layout, so it has no locale, fonts or providers. English is the default per lang.md.
export default function GlobalError({ error, reset }: { error: Error; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <html lang="en">
      <body className="grid min-h-screen place-items-center bg-bg p-4 text-text">
        <div className="max-w-md text-center">
          <h1 className="text-h1">{en.boundary.title}</h1>
          <p className="mt-2 text-muted">{en.boundary.body}</p>
          <button
            type="button"
            onClick={reset}
            className="mt-4 h-12 rounded bg-primary px-5 font-semibold text-on-primary"
          >
            {en.boundary.retry}
          </button>
        </div>
      </body>
    </html>
  );
}

