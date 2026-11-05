import { LocaleLink } from '@/components/ui/locale-link';
import { SectionHeading } from '@/components/ui/section-heading';
import type { BrandRailSectionData } from '@/types/api';

export function BrandRail({ section }: { section: BrandRailSectionData }) {
  return (
    <section aria-labelledby="brands-title" className="page-container">
      <SectionHeading id="brands-title" title={section.title ?? ''} />
      <ul className="no-scrollbar flex items-center gap-x-1 overflow-x-auto border-y border-border">
        {section.brands.map((brand) => (
          <li key={brand.slug} className="shrink-0">
            <LocaleLink
              href={`/brand/${brand.slug}`}
              className="flex min-h-14 items-center px-4 text-h3 font-bold text-muted hover:text-text"
            >
              {brand.name}
            </LocaleLink>
          </li>
        ))}
      </ul>
    </section>
  );
}

