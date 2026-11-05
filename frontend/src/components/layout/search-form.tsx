import { useTranslations } from 'next-intl';
import { Search } from 'lucide-react';
import { localePath } from '@/lib/utils';
import type { Locale, MenuNode } from '@/types/api';

interface SearchFormProps {
  locale: Locale;
  menu: MenuNode[];
  withScope?: boolean;
}

/** A plain GET form: search works before hydration and on any phone. */
export function SearchForm({ locale, menu, withScope = false }: SearchFormProps) {
  const t = useTranslations('common.header');

  return (
    <form
      role="search"
      action={localePath(locale, '/search')}
      className="flex h-11 overflow-hidden rounded border border-border bg-surface-2 focus-within:border-primary"
    >
      {withScope ? (
        <select
          name="category"
          aria-label={t('scopeLabel')}
          className="max-w-44 border-e border-border bg-transparent px-2 text-body-sm text-text"
        >
          <option value="">{t('scopeAll')}</option>
          {menu.map((node) => (
            <option key={node.slug} value={node.slug}>
              {node.name}
            </option>
          ))}
        </select>
      ) : null}
      <input
        type="search"
        name="q"
        required
        aria-label={t('searchLabel')}
        placeholder={t('searchPlaceholder')}
        className="min-w-0 flex-1 bg-transparent px-3 text-body text-text outline-none placeholder:text-muted"
      />
      <button
        type="submit"
        aria-label={t('searchSubmit')}
        className="grid w-12 place-items-center text-muted hover:bg-surface-3 hover:text-text"
      >
        <Search aria-hidden size={20} strokeWidth={1.75} />
      </button>
    </form>
  );
}

