'use client';

import { Truck } from 'lucide-react';
import { useZoneStore } from '@/features/zone/store';
import { DEFAULT_ZONE } from '@/lib/constants';
import { money } from '@/lib/format';
import type { Locale, ProductSummary } from '@/types/api';

interface DeliveryLineProps {
  delivery: ProductSummary['delivery'];
  locale: Locale;
}

export function DeliveryLine({ delivery, locale }: DeliveryLineProps) {
  const zone = useZoneStore((state) =>
    state.code === DEFAULT_ZONE ? undefined : state.zones.find((item) => item.code === state.code),
  );
  const fee = zone?.fee_amount ?? delivery.fee_amount;
  const eta = zone?.eta_text ?? delivery.eta_text;

  return (
    <p className="tabular mt-1 flex items-center gap-1 text-caption font-normal text-muted">
      <Truck aria-hidden size={14} strokeWidth={1.75} className="shrink-0" />
      {money(fee, locale)}
      {' · '}
      {eta}
    </p>
  );
}

