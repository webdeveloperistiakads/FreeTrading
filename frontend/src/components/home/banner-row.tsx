import Image from 'next/image';
import { LocaleLink } from '@/components/ui/locale-link';
import type { BannerRowSectionData } from '@/types/api';

export function BannerRow({ section }: { section: BannerRowSectionData }) {
  return (
    <section className="page-container">
      <ul className="no-scrollbar flex gap-3 overflow-x-auto md:grid md:grid-cols-3">
        {section.banners.map((banner) => (
          <li key={banner.id} className="w-[82%] shrink-0 md:w-auto">
            <LocaleLink href={banner.link} className="block overflow-hidden rounded-lg">
              <Image
                src={banner.image_mobile_path}
                alt={banner.alt}
                width={800}
                height={360}
                sizes="(min-width: 768px) 33vw, 82vw"
                className="h-auto w-full"
              />
            </LocaleLink>
          </li>
        ))}
      </ul>
    </section>
  );
}

