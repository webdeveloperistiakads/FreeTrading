import { getCategories, getProducts } from "@/lib/api";

function distance(a: string, b: string): number {
  const prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    let diag = prev[0] as number;
    prev[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const tmp = prev[j] as number;
      prev[j] = Math.min((prev[j] as number) + 1, (prev[j - 1] as number) + 1, diag + (a[i - 1] === b[j - 1] ? 0 : 1));
      diag = tmp;
    }
  }
  return prev[b.length] as number;
}

/**
 * "Did you mean": if the missing URL looks like a product or category slug, returns the closest real page.
 * Simple fuzzy match (edit distance, or one slug containing the other) on the mock data.
 */
export async function closestPage(pathname: string): Promise<{ label: string; href: string } | null> {
  const seg = decodeURIComponent(pathname).split("/").filter(Boolean).pop()?.toLowerCase().replace(/[^a-z0-9-]/g, "") ?? "";
  if (seg.length < 4) return null;
  const [cats, prods] = await Promise.all([getCategories(), getProducts({ pageSize: 500 })]);
  const candidates = [
    ...cats.map((c) => ({ slug: c.slug, label: c.name, href: `/c/${c.slug}` })),
    ...prods.items.map((p) => ({ slug: p.slug, label: p.title, href: `/p/${p.slug}` })),
  ];
  let best: { label: string; href: string } | null = null;
  let bestScore = Infinity;
  for (const c of candidates) {
    const d = distance(seg, c.slug);
    const contains = seg.length >= 5 && (c.slug.includes(seg) || seg.includes(c.slug));
    const score = contains ? Math.min(d, 2) : d;
    const limit = Math.max(2, Math.floor(Math.min(seg.length, c.slug.length) * 0.25));
    if (score <= limit && score < bestScore) {
      bestScore = score;
      best = { label: c.label, href: c.href };
    }
  }
  return best;
}
