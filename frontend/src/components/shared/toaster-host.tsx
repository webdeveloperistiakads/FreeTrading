'use client';

import dynamic from 'next/dynamic';
import { useTheme } from 'next-themes';

// Toasts only appear after an interaction, so sonner stays out of the first-load bundle.
const Toaster = dynamic(() => import('sonner').then((module) => module.Toaster), { ssr: false });

export function ToasterHost() {
  const { resolvedTheme } = useTheme();
  return (
    <Toaster
      theme={resolvedTheme === 'dark' ? 'dark' : 'light'}
      position="top-center"
      toastOptions={{
        classNames: {
          toast: '!rounded !border !border-border !bg-surface !font-sans !text-text !shadow-2',
          actionButton: '!bg-primary !text-on-primary',
        },
      }}
    />
  );
}

