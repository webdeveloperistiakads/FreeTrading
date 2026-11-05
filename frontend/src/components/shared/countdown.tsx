'use client';

import { useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { AnimatePresence, LazyMotion, m, useReducedMotion } from 'framer-motion';
import { useCountdown } from '@/hooks/use-countdown';
import { clockDigits } from '@/lib/format';
import type { Locale } from '@/types/api';

export interface CountdownLabels {
  hours: string;
  minutes: string;
  seconds: string;
  /** Pattern with {time}, resolved here because the value changes every second. */
  timer: string;
}

interface CountdownProps {
  endsAt: string;
  locale: Locale;
  labels: CountdownLabels;
}

const MS_PER_SECOND = 1000;
const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 3600;
const FLIP = { duration: 0.12, ease: 'easeOut' } as const;

const loadFeatures = () => import('@/components/shared/motion-features').then((module) => module.default);

function Digit({ value, animate }: { value: string; animate: boolean }) {
  if (!animate) return <span className="inline-block">{value}</span>;
  return (
    <span className="relative inline-block overflow-hidden align-top">
      <AnimatePresence initial={false} mode="popLayout">
        <m.span
          key={value}
          className="inline-block"
          initial={{ y: '-100%', opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: '100%', opacity: 0 }}
          transition={FLIP}
        >
          {value}
        </m.span>
      </AnimatePresence>
    </span>
  );
}

function Segment({ value, label, animate }: { value: string; label: string; animate: boolean }) {
  return (
    <span className="tabular flex min-w-10 flex-col items-center rounded-sm bg-sale-soft px-1.5 py-0.5 text-sale">
      <span aria-hidden className="text-price" dir="ltr">
        {[...value].map((digit, index) => (
          <Digit key={index} value={digit} animate={animate} />
        ))}
      </span>
      <span aria-hidden className="text-caption">
        {label}
      </span>
    </span>
  );
}

export function Countdown({ endsAt, locale, labels }: CountdownProps) {
  const remaining = useCountdown(endsAt);
  const reducedMotion = useReducedMotion();
  const router = useRouter();
  const refreshedFor = useRef<string | null>(null);

  useEffect(() => {
    if (remaining === 0 && refreshedFor.current !== endsAt) {
      refreshedFor.current = endsAt;
      router.refresh();
    }
  }, [remaining, endsAt, router]);

  if (remaining === 0) return null;

  const total = remaining === null ? null : Math.floor(remaining / MS_PER_SECOND);
  const part = (value: number) => (total === null ? '--' : clockDigits(value, locale));
  const hours = part(Math.floor((total ?? 0) / SECONDS_PER_HOUR));
  const minutes = part(Math.floor(((total ?? 0) % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE));
  const seconds = part((total ?? 0) % SECONDS_PER_MINUTE);
  const animate = total !== null && !reducedMotion;

  return (
    <LazyMotion features={loadFeatures} strict>
      <div role="timer" aria-label={labels.timer.replace('{time}', `${hours}:${minutes}:${seconds}`)} className="flex gap-1">
        <Segment value={hours} label={labels.hours} animate={animate} />
        <Segment value={minutes} label={labels.minutes} animate={animate} />
        <Segment value={seconds} label={labels.seconds} animate={animate} />
      </div>
    </LazyMotion>
  );
}

