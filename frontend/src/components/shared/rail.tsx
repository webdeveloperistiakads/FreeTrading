'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { cn } from '@/lib/utils';

interface RailProps {
  children: ReactNode;
  labels: { back: string; forward: string };
}

const SCROLL_PAGE_RATIO = 0.85;

/** Sideways shelf using native scrolling, so touch needs no JS and only the desktop buttons do. */
export function Rail({ children, labels }: RailProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const [edges, setEdges] = useState({ start: true, end: false });

  useEffect(() => {
    const element = scroller.current;
    if (!element) return;
    const update = () => {
      const position = Math.abs(element.scrollLeft);
      setEdges({
        start: position < 1,
        end: position + element.clientWidth >= element.scrollWidth - 1,
      });
    };
    update();
    element.addEventListener('scroll', update, { passive: true });
    return () => element.removeEventListener('scroll', update);
  }, []);

  const scroll = (direction: 1 | -1) => {
    const element = scroller.current;
    if (!element) return;
    element.scrollBy({ left: direction * element.clientWidth * SCROLL_PAGE_RATIO, behavior: 'smooth' });
  };

  const buttonClass =
    'absolute top-1/2 z-20 hidden size-11 -translate-y-1/2 place-items-center rounded-full border border-border-strong bg-surface text-text shadow-2 hover:bg-surface-2 disabled:invisible lg:grid';

  return (
    <div className="relative">
      <button
        type="button"
        aria-label={labels.back}
        disabled={edges.start}
        onClick={() => scroll(-1)}
        className={cn(buttonClass, '-start-3')}
      >
        <ChevronLeft aria-hidden size={20} strokeWidth={1.75} />
      </button>
      <div ref={scroller} className="no-scrollbar overflow-x-auto overscroll-x-contain rounded border border-border bg-surface">
        {children}
      </div>
      <button
        type="button"
        aria-label={labels.forward}
        disabled={edges.end}
        onClick={() => scroll(1)}
        className={cn(buttonClass, '-end-3')}
      >
        <ChevronRight aria-hidden size={20} strokeWidth={1.75} />
      </button>
    </div>
  );
}

