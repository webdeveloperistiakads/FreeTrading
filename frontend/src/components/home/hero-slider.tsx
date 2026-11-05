'use client';

import { useCallback, useEffect, useState, type ReactNode } from 'react';
import useEmblaCarousel from 'embla-carousel-react';
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react';
import { number } from '@/lib/format';
import { cn } from '@/lib/utils';
import type { Locale } from '@/types/api';

interface HeroSliderProps {
  slides: ReactNode[];
  autoplayMs: number;
  locale: Locale;
  labels: { region: string; previous: string; next: string; pause: string; play: string; goTo: string };
}

const CONTROL = 'grid size-11 place-items-center rounded-full border border-border bg-surface text-text';

export function HeroSlider({ slides, autoplayMs, locale, labels }: HeroSliderProps) {
  const [viewport, embla] = useEmblaCarousel({ loop: true });
  const [selected, setSelected] = useState(0);
  // Off until the effect below confirms the shopper has not asked for reduced motion.
  const [playing, setPlaying] = useState(false);
  const [held, setHeld] = useState(false);

  useEffect(() => {
    setPlaying(!window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }, []);

  useEffect(() => {
    if (!embla) return;
    const onSelect = () => setSelected(embla.selectedScrollSnap());
    embla.on('select', onSelect);
    return () => {
      embla.off('select', onSelect);
    };
  }, [embla]);

  useEffect(() => {
    if (!embla || !playing || held) return;
    const timer = setInterval(() => embla.scrollNext(), autoplayMs);
    return () => clearInterval(timer);
  }, [embla, playing, held, autoplayMs]);

  const hold = useCallback(() => setHeld(true), []);
  const release = useCallback(() => setHeld(false), []);

  return (
    <div
      role="region"
      aria-roledescription="carousel"
      aria-label={labels.region}
      className="relative aspect-[3/2] overflow-hidden rounded-lg bg-surface-2 md:aspect-[16/5] xl:aspect-auto xl:h-full xl:min-h-[276px]"
      onMouseEnter={hold}
      onMouseLeave={release}
      onTouchStart={hold}
      onTouchEnd={release}
      onFocusCapture={hold}
      onBlurCapture={release}
    >
      <div ref={viewport} className="absolute inset-0 overflow-hidden">
        <div className="flex h-full">
          {slides.map((slide, index) => (
            <div key={index} className="h-full min-w-0 flex-[0_0_100%]" inert={index !== selected}>
              {slide}
            </div>
          ))}
        </div>
      </div>

      <div className="absolute bottom-1 end-1 flex items-center gap-1">
        <button
          type="button"
          aria-label={playing ? labels.pause : labels.play}
          onClick={() => setPlaying((value) => !value)}
          className={CONTROL}
        >
          {playing ? <Pause aria-hidden size={16} strokeWidth={1.75} /> : <Play aria-hidden size={16} strokeWidth={1.75} />}
        </button>
        <button type="button" aria-label={labels.previous} onClick={() => embla?.scrollPrev()} className={cn(CONTROL, 'max-md:hidden')}>
          <ChevronLeft aria-hidden size={20} strokeWidth={1.75} />
        </button>
        <button type="button" aria-label={labels.next} onClick={() => embla?.scrollNext()} className={cn(CONTROL, 'max-md:hidden')}>
          <ChevronRight aria-hidden size={20} strokeWidth={1.75} />
        </button>
      </div>

      <div className="absolute bottom-1 start-1/2 flex -translate-x-1/2 rounded-full border border-border bg-surface">
        {slides.map((_, index) => (
          <button
            key={index}
            type="button"
            aria-label={labels.goTo.replace('{number}', number(index + 1, locale))}
            aria-current={index === selected}
            onClick={() => embla?.scrollTo(index)}
            className="grid size-11 place-items-center"
          >
            <span
              className={cn(
                'size-2.5 rounded-full border border-text',
                index === selected ? 'bg-text' : 'bg-transparent',
              )}
            />
          </button>
        ))}
      </div>
    </div>
  );
}

