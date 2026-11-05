import { ChevronDown } from 'lucide-react';
import { SectionHeading } from '@/components/ui/section-heading';
import type { FaqSectionData } from '@/types/api';

/** Native <details> gives keyboard support and exposes the answers to crawlers without any JS. */
export function FaqAccordion({ section }: { section: FaqSectionData }) {
  return (
    <section aria-labelledby="faq-title" className="page-container">
      <SectionHeading id="faq-title" title={section.title ?? ''} />
      <div className="divide-y divide-border rounded border border-border bg-surface">
        {section.faqs.map((faq) => (
          <details key={faq.id} name="faq" className="group">
            <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 px-4 py-2 text-body font-medium [&::-webkit-details-marker]:hidden">
              {faq.question}
              <ChevronDown
                aria-hidden
                size={20}
                strokeWidth={1.75}
                className="shrink-0 text-muted transition-transform duration-fast group-open:rotate-180"
              />
            </summary>
            <p className="px-4 pb-4 text-body-sm text-muted">{faq.answer}</p>
          </details>
        ))}
      </div>
    </section>
  );
}

