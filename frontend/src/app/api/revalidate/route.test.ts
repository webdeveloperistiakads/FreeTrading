import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('next/cache', () => ({ revalidateTag: vi.fn(), revalidatePath: vi.fn() }));

import { revalidatePath, revalidateTag } from 'next/cache';
import { POST } from './route';

function request(secret = 'test-secret', body = '{"tags":["home"]}') {
  return new Request('http://localhost:3000/api/revalidate', {
    method: 'POST',
    headers: { 'x-revalidate-secret': secret },
    body,
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.stubEnv('REVALIDATE_SECRET', 'test-secret');
});
afterEach(() => vi.unstubAllEnvs());

describe('revalidation authentication', () => {
  it.each([undefined, ''])('returns 401 when the configured secret is %s', async (secret) => {
    vi.stubEnv('REVALIDATE_SECRET', secret);
    const response = await POST(request());
    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({ error: { code: 'unauthenticated', message: 'Unauthenticated' } });
    expect(revalidateTag).not.toHaveBeenCalled();
    expect(revalidatePath).not.toHaveBeenCalled();
  });

  it('keeps rejecting an incorrect secret with 403', async () => {
    expect((await POST(request('wrong-secret'))).status).toBe(403);
    expect(revalidateTag).not.toHaveBeenCalled();
  });

  it('validates the body after authentication', async () => {
    expect((await POST(request('test-secret', '{}'))).status).toBe(400);
    expect(revalidateTag).not.toHaveBeenCalled();
  });

  it('revalidates only after a matching secret and valid tags', async () => {
    expect((await POST(request())).status).toBe(200);
    expect(revalidateTag).toHaveBeenCalledWith('home');
    expect(revalidatePath).toHaveBeenCalledWith('/[locale]', 'page');
  });
});
