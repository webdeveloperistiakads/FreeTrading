import { afterEach, describe, expect, it, vi } from 'vitest';
import { getSiteUrl, isNoindex } from './site-config';

afterEach(() => vi.unstubAllEnvs());

describe('site URL', () => {
  it('prefers the explicit production URL over Vercel', () => {
    vi.stubEnv('NEXT_PUBLIC_SITE_URL', 'https://freyatradingbd.com/');
    vi.stubEnv('VERCEL_URL', 'test.vercel.app');
    expect(getSiteUrl()).toBe('https://freyatradingbd.com');
  });

  it.each(['preview', 'production', 'development'])('uses the Vercel host in %s', (environment) => {
    vi.stubEnv('NEXT_PUBLIC_SITE_URL', '');
    vi.stubEnv('VERCEL_ENV', environment);
    vi.stubEnv('VERCEL_URL', 'test.vercel.app');
    expect(getSiteUrl()).toBe('https://test.vercel.app');
  });

  it('falls back to localhost without either URL', () => {
    vi.stubEnv('NEXT_PUBLIC_SITE_URL', undefined);
    vi.stubEnv('VERCEL_URL', undefined);
    expect(getSiteUrl()).toBe('http://localhost:3000');
  });
});

describe('indexing', () => {
  it.each(['true', 'false', undefined])('never indexes a Vercel preview, with flag %s', (flag) => {
    vi.stubEnv('VERCEL_ENV', 'preview');
    vi.stubEnv('NEXT_PUBLIC_NOINDEX', flag);
    expect(isNoindex()).toBe(true);
  });

  it('honours explicit noindex outside Vercel', () => {
    vi.stubEnv('VERCEL_ENV', undefined);
    vi.stubEnv('NEXT_PUBLIC_NOINDEX', 'true');
    expect(isNoindex()).toBe(true);
  });

  it.each(['production', 'development', undefined])('keeps normal indexing in %s', (environment) => {
    vi.stubEnv('VERCEL_ENV', environment);
    vi.stubEnv('NEXT_PUBLIC_NOINDEX', 'false');
    expect(isNoindex()).toBe(false);
  });
});
