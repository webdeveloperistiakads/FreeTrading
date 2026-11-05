'use client';

import { useRef, useState, type ComponentType, type KeyboardEvent, type ReactNode } from 'react';
import type { AbstractIntlMessages } from 'next-intl';
import type { ShelfResultsProps } from '@/components/home/feed-results';
import { useZoneStore } from '@/features/zone/store';
import { api } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import type { Locale, ProductSummary } from '@/types/api';

const TAB_RAIL_SIZE = 8;

interface ProductTabsProps {
  label: string;
  /** A null slug is the tab already rendered on the server as `children`. */
  tabs: { key: string; label: string; category_slug: string | null }[];
  children: ReactNode;
  locale: Locale;
  messages: AbstractIntlMessages;
  labels: { back: string; forward: string; loading: string; failed: string };
}

/** Only the first tab ships in the page; the others load once on first use and stay cached in state. */
export function ProductTabs({ label, tabs, children, locale, messages, labels }: ProductTabsProps) {
  const [active, setActive] = useState(0);
  const [loaded, setLoaded] = useState<Record<string, ProductSummary[]>>({});
  const [failed, setFailed] = useState<string | null>(null);
  const [Shelf, setShelf] = useState<ComponentType<ShelfResultsProps> | null>(null);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const zone = useZoneStore((state) => state.code);

  const select = async (index: number) => {
    setActive(index);
    setFailed(null);
    const tab = tabs[index];
    if (!tab?.category_slug || loaded[tab.key]) return;
    try {
      const [{ ShelfResults }, { data }] = await Promise.all([
        import('@/components/home/feed-results'),
        api.get<ProductSummary[]>(`/categories/${tab.category_slug}/products`, {
          locale,
          zone,
          params: { sort: 'best_selling', per_page: TAB_RAIL_SIZE },
        }),
      ]);
      setShelf(() => ShelfResults);
      setLoaded((current) => ({ ...current, [tab.key]: data }));
    } catch {
      setFailed(tab.key);
    }
  };

  const move = (index: number) => {
    const next = (index + tabs.length) % tabs.length;
    void select(next);
    buttons.current[next]?.focus();
  };

  const onKeyDown = (event: KeyboardEvent) => {
    const keys: Record<string, () => void> = {
      ArrowRight: () => move(active + 1),
      ArrowLeft: () => move(active - 1),
      Home: () => move(0),
      End: () => move(tabs.length - 1),
    };
    const action = keys[event.key];
    if (action) {
      event.preventDefault();
      action();
    }
  };

  const activeTab = tabs[active];
  const products = activeTab ? loaded[activeTab.key] : undefined;
  const waiting = active !== 0 && !products && failed !== activeTab?.key;

  return (
    <>
      <div
        role="tablist"
        aria-label={label}
        onKeyDown={onKeyDown}
        className="no-scrollbar mb-3 flex gap-1 overflow-x-auto"
      >
        {tabs.map((tab, index) => (
          <button
            key={tab.key}
            ref={(element) => {
              buttons.current[index] = element;
            }}
            id={`tab-${tab.key}`}
            type="button"
            role="tab"
            aria-selected={index === active}
            aria-controls="best-sellers-panel"
            tabIndex={index === active ? 0 : -1}
            onClick={() => void select(index)}
            className={cn(
              'min-h-11 shrink-0 rounded-sm border-b-2 px-3 text-body-sm',
              index === active
                ? 'border-primary font-semibold text-primary'
                : 'border-transparent text-muted hover:text-text',
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div
        id="best-sellers-panel"
        role="tabpanel"
        aria-labelledby={`tab-${activeTab?.key}`}
        aria-busy={waiting}
      >
        {/* Kept mounted so returning to the first tab needs no work. */}
        <div hidden={active !== 0}>{children}</div>
        {products && Shelf && active !== 0 ? (
          <Shelf products={products} locale={locale} messages={messages} labels={labels} />
        ) : null}
        {failed === activeTab?.key ? (
          <p className="py-8 text-center text-body-sm text-danger">{labels.failed}</p>
        ) : null}
        {waiting ? (
          <div className="skeleton grid min-h-80 place-items-center rounded text-body-sm text-muted">
            {labels.loading}
          </div>
        ) : null}
      </div>
    </>
  );
}

