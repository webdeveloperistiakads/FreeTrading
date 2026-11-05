'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronDown, MapPin } from 'lucide-react';
import { useZoneStore } from '@/features/zone/store';
import { useDismiss } from '@/hooks/use-dismiss';
import { money } from '@/lib/format';
import { cn } from '@/lib/utils';
import type { Locale, Zone } from '@/types/api';

interface ZonePickerProps {
  zones: Zone[];
  locale: Locale;
  labels: { deliverTo: string; title: string; help: string };
  compact?: boolean;
}

export function ZonePicker({ zones, locale, labels, compact = false }: ZonePickerProps) {
  const code = useZoneStore((state) => state.code);
  const init = useZoneStore((state) => state.init);
  const choose = useZoneStore((state) => state.choose);
  const [open, setOpen] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(container, open, close);

  useEffect(() => init(zones), [init, zones]);

  const selected = zones.find((zone) => zone.code === code) ?? zones[0];

  return (
    <div ref={container} className="relative">
      <button
        type="button"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={`${labels.deliverTo} ${selected?.name ?? ''}`}
        onClick={() => setOpen((value) => !value)}
        className={cn(
          'flex items-center gap-1 rounded text-body-sm hover:bg-surface-2',
          compact ? 'h-11 px-1' : 'h-9 px-2',
        )}
      >
        <MapPin aria-hidden size={16} strokeWidth={1.75} className="shrink-0 text-muted" />
        {compact ? null : <span className="text-muted">{labels.deliverTo}</span>}
        <span className="whitespace-nowrap font-semibold">{selected?.name}</span>
        {compact ? null : <ChevronDown aria-hidden size={16} strokeWidth={1.75} className="shrink-0 text-muted" />}
      </button>
      {open ? (
        <div
          role="dialog"
          aria-label={labels.title}
          className="absolute z-40 mt-1 w-72 max-w-[calc(100vw-24px)] rounded border border-border bg-surface p-3 shadow-2 max-lg:-start-20"
        >
          <p className="text-body-sm font-semibold">{labels.title}</p>
          <p className="mt-0.5 text-caption font-normal text-muted">{labels.help}</p>
          <ul className="mt-2">
            {zones.map((zone) => (
              <li key={zone.code}>
                <button
                  type="button"
                  aria-pressed={zone.code === code}
                  onClick={() => {
                    choose(zone.code);
                    close();
                  }}
                  className={cn(
                    'flex min-h-11 w-full items-center justify-between gap-3 rounded-sm px-2 text-start text-body-sm hover:bg-surface-2',
                    zone.code === code && 'bg-primary-soft font-semibold',
                  )}
                >
                  <span>{zone.name}</span>
                  <span className="tabular shrink-0 text-muted">
                    {money(zone.fee_amount, locale)}
                    {' · '}
                    {zone.eta_text}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

