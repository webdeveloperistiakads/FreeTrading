/** Reading whole lists through the existing cursor calls, with a ceiling so a big shop stays quick. */

export interface Page<T> {
  items: T[];
  next_cursor?: string | null;
}

export interface Pages<T> {
  items: T[];
  /** Set when the ceiling was reached and there is more. */
  next_cursor: string | null;
}

/** Follows the cursor. Stops at the end, after `maxPages`, or once `enough` says the newest-first list went far enough back. */
export async function readPages<T>(
  load: (cursor?: string) => Promise<Page<T>>,
  { maxPages = 10, enough, from }: { maxPages?: number; enough?: (page: T[]) => boolean; from?: string } = {},
): Promise<Pages<T>> {
  const items: T[] = [];
  let cursor = from;
  for (let page = 0; page < maxPages; page++) {
    const answer = await load(cursor);
    items.push(...answer.items);
    cursor = answer.next_cursor ?? undefined;
    if (!cursor || enough?.(answer.items)) break;
  }
  return { items, next_cursor: cursor ?? null };
}

/** `job` over every item, a few at a time, answers in the same order. */
export async function mapLimit<T, R>(items: readonly T[], limit: number, job: (item: T) => Promise<R>): Promise<R[]> {
  const out = new Array<R>(items.length);
  let next = 0;
  const worker = async () => {
    while (next < items.length) {
      const i = next++;
      out[i] = await job(items[i]!);
    }
  };
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, worker));
  return out;
}
