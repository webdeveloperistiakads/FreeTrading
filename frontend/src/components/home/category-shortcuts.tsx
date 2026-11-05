import Image from 'next/image';
import { LocaleLink } from '@/components/ui/locale-link';
import { SectionHeading } from '@/components/ui/section-heading';
import type { HtmlSectionData } from '@/types/api';

export function CategoryShortcuts({ section }: { section: HtmlSectionData }) {
  return (
    <section id="categories" aria-labelledby="categories-title" className="page-container scroll-mt-3">
      <SectionHeading id="categories-title" title={section.title ?? ''} />
      <div className="no-scrollbar overflow-x-auto rounded border border-border bg-surface">
        <ul className="grid auto-cols-[84px] grid-flow-col grid-rows-2 md:grid-flow-row md:grid-cols-8 md:grid-rows-none">
          {section.categories?.map((category) => (
            <li key={category.slug} className="-mb-px -me-px border-b border-e border-border">
              <LocaleLink
                href={`/category/${category.slug}`}
                className="flex h-full min-h-[92px] flex-col items-center gap-1.5 px-1.5 py-2.5 text-center text-caption hover:bg-surface-2"
              >
                <Image src={category.icon} alt="" width={40} height={40} className="rounded-sm" />
                {category.name}
              </LocaleLink>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

