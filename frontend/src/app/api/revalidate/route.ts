import { timingSafeEqual } from 'node:crypto';
import { revalidatePath, revalidateTag } from 'next/cache';
import { NextResponse } from 'next/server';
import { HOME_CACHE_TAG } from '@/lib/constants';

function secretMatches(received: string | null): boolean {
  const expected = process.env.REVALIDATE_SECRET;
  if (!expected || !received) return false;
  const a = Buffer.from(received);
  const b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

function parseTags(body: unknown): string[] | null {
  if (typeof body !== 'object' || body === null || !('tags' in body) || !Array.isArray(body.tags)) return null;
  const tags = body.tags.filter((tag): tag is string => typeof tag === 'string' && tag.length > 0);
  return tags.length > 0 ? tags : null;
}

export async function POST(request: Request) {
  if (!process.env.REVALIDATE_SECRET) {
    return NextResponse.json({ error: { code: 'unauthenticated', message: 'Unauthenticated' } }, { status: 401 });
  }

  if (!secretMatches(request.headers.get('x-revalidate-secret'))) {
    return NextResponse.json({ error: { code: 'forbidden', message: 'Forbidden' } }, { status: 403 });
  }

  const tags = parseTags(await request.json().catch(() => null));
  if (!tags) {
    return NextResponse.json(
      { error: { code: 'bad_request', message: 'Body must be { "tags": string[] }' } },
      { status: 400 },
    );
  }

  tags.forEach((tag) => revalidateTag(tag));
  // Mock mode has no fetch for the tag to attach to, so the page itself is refreshed as well.
  if (tags.includes(HOME_CACHE_TAG)) revalidatePath('/[locale]', 'page');

  return NextResponse.json({ data: { revalidated: tags }, meta: {} });
}

