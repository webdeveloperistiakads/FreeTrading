import { ProductShelf } from '@/components/home/product-shelf';
import { SectionHeading } from '@/components/ui/section-heading';
import type { ProductRailSectionData } from '@/types/api';

export function ProductRail({ section }: { section: ProductRailSectionData }) {
  const id = `rail-${section.id}-title`;
  return (
    <section aria-labelledby={id} className="page-container">
      <SectionHeading id={id} title={section.title ?? ''} />
      <ProductShelf products={section.products} />
    </section>
  );
}

