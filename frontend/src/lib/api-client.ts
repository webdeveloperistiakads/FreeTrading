import type { ApiEnvelope, ApiErrorBody, Locale } from '@/types/api';
import { DEFAULT_LOCALE } from '@/lib/constants';

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fields?: Record<string, string[]>,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export interface RequestOptions {
  locale?: Locale;
  params?: Record<string, string | number>;
  /** Next data-cache lifetime in seconds. Leave out for an uncached request. */
  revalidate?: number;
  tags?: string[];
  /** Sent as X-Zone so cards show the customer's fee and ETA (api.md §1). */
  zone?: string;
  /**
   * Server-side session forwarding. Callers on protected routes pass `(await cookies()).toString()`.
   * It is explicit because reading cookies() here would make every public ISR page dynamic.
   */
  cookieHeader?: string;
}

const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === 'true';
const API_BASE = `${process.env.NEXT_PUBLIC_API_URL ?? ''}/api/v1`;

function isErrorBody(body: unknown): body is ApiErrorBody {
  return typeof body === 'object' && body !== null && 'error' in body;
}

async function get<T, M = Record<string, unknown>>(
  path: string,
  options: RequestOptions = {},
): Promise<ApiEnvelope<T, M>> {
  const { locale = DEFAULT_LOCALE, params, revalidate, tags, zone, cookieHeader } = options;

  if (USE_MOCKS) {
    // Loaded on demand so the fixtures never reach a browser bundle until a client call needs them.
    const { mockGet } = await import('@/mocks/router');
    return mockGet<T, M>(path, { locale, params, zone });
  }

  const query = params
    ? `?${new URLSearchParams(Object.entries(params).map(([key, value]) => [key, String(value)]))}`
    : '';

  const response = await fetch(`${API_BASE}${path}${query}`, {
    headers: {
      Accept: 'application/json',
      'Accept-Language': locale,
      ...(zone ? { 'X-Zone': zone } : {}),
      ...(cookieHeader ? { Cookie: cookieHeader } : {}),
    },
    credentials: 'include',
    ...(revalidate === undefined ? {} : { next: { revalidate, tags } }),
  });

  const body: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    if (isErrorBody(body)) {
      throw new ApiError(response.status, body.error.code, body.error.message, body.error.fields);
    }
    throw new ApiError(response.status, 'server_error', response.statusText);
  }

  return body as ApiEnvelope<T, M>;
}

/**
 * Countdown contract (frontend.md §7): the difference between the server clock and the phone clock.
 * ISR HTML cannot carry a live time, so this reads the Date header of a same-origin HEAD request.
 */
async function serverClockOffsetMs(): Promise<number> {
  const startedAt = Date.now();
  const response = await fetch(window.location.pathname, { method: 'HEAD', cache: 'no-store' });
  const serverDate = response.headers.get('date');
  if (!serverDate) return 0;
  const roundTripMidpoint = (startedAt + Date.now()) / 2;
  return new Date(serverDate).getTime() - roundTripMidpoint;
}

export const api = { get, serverClockOffsetMs };

