'use client';

import { useCallback, useRef, useState, useSyncExternalStore } from 'react';
import { useTheme } from 'next-themes';
import { Monitor, Moon, Sun } from 'lucide-react';
import { useDismiss } from '@/hooks/use-dismiss';
import { cn } from '@/lib/utils';

interface ThemeToggleProps {
  labels: { label: string; light: string; dark: string; system: string };
}

const OPTIONS = [
  { value: 'light', Icon: Sun },
  { value: 'dark', Icon: Moon },
  { value: 'system', Icon: Monitor },
] as const;

const noop = () => () => undefined;

export function ThemeToggle({ labels }: ThemeToggleProps) {
  const { theme, setTheme } = useTheme();
  const mounted = useSyncExternalStore(noop, () => true, () => false);
  const [open, setOpen] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(container, open, close);

  const current = mounted ? (theme ?? 'system') : 'system';
  const CurrentIcon = OPTIONS.find((option) => option.value === current)?.Icon ?? Monitor;

  return (
    <div ref={container} className="relative">
      <button
        type="button"
        aria-label={labels.label}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className="grid size-11 place-items-center rounded text-text hover:bg-surface-2 lg:size-9"
      >
        <CurrentIcon aria-hidden size={20} strokeWidth={1.75} />
      </button>
      {open ? (
        <div role="menu" className="absolute end-0 z-40 mt-1 w-36 rounded border border-border bg-surface p-1 shadow-2">
          {OPTIONS.map(({ value, Icon }) => (
            <button
              key={value}
              type="button"
              role="menuitemradio"
              aria-checked={current === value}
              onClick={() => {
                setTheme(value);
                close();
              }}
              className={cn(
                'flex min-h-11 w-full items-center gap-2 rounded-sm px-2 text-body-sm hover:bg-surface-2',
                current === value && 'font-semibold text-primary',
              )}
            >
              <Icon aria-hidden size={16} strokeWidth={1.75} />
              {labels[value]}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

