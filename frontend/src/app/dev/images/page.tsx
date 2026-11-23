import { notFound } from "next/navigation";
import fs from "node:fs";
import { getCategories, getProducts } from "@/lib/api";

export const metadata = { title: "Dev: all images", robots: { index: false } };

const onDisk = (p: string) => fs.existsSync(`public${p}`);

/** Development only: every product and category photo in one grid, with its name, so they can be checked at a glance. */
export default async function DevImages() {
  if (process.env.NODE_ENV === "production") notFound();
  const [cats, prods] = await Promise.all([getCategories(), getProducts({ filters: {}, sort: "best", page: 1, pageSize: 500 })]);
  const slot = (src: string | undefined, name: string, key: string) => (
    <figure key={key} className="m-0">
      <div className="aspect-square overflow-hidden rounded-lg border border-line bg-[#f1f1ef]">
        {src && onDisk(src) ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={src} alt={name} loading="lazy" className="size-full object-cover" />
        ) : (
          <div className="flex size-full items-center justify-center bg-red-500/10 text-xs font-bold text-red-600">MISSING</div>
        )}
      </div>
      <figcaption className="mt-1 line-clamp-2 text-[11px] leading-tight">{name}</figcaption>
    </figure>
  );
  return (
    <div className="container-page space-y-8 py-8">
      <h1 className="text-2xl">Image check</h1>
      <section className="space-y-3">
        <h2 className="text-lg">Categories ({cats.length})</h2>
        <div className="grid grid-cols-4 gap-3 md:grid-cols-6 lg:grid-cols-12">{cats.map((c) => slot(c.image, c.name, c.slug))}</div>
      </section>
      <section className="space-y-3">
        <h2 className="text-lg">Products ({prods.items.length})</h2>
        <div className="grid grid-cols-3 gap-3 md:grid-cols-6 lg:grid-cols-10">
          {prods.items.flatMap((p) => [0, 1, 2].map((i) => slot(p.images?.[i], `${p.title} (${i + 1})`, `${p.id}-${i}`)))}
        </div>
      </section>
    </div>
  );
}
