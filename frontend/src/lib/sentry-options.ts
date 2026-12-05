/**
 * Error reporting (Sentry). Off unless a DSN is set. It reports where something broke, never what a
 * person sent: no cookies, headers, bodies, query strings or user details.
 */
type SentryEvent = { request?: object; user?: unknown; extra?: unknown; breadcrumbs?: unknown };

const PHONE = /(?<!\d)(?:\+?88)?01[3-9]\d{8}(?!\d)/g;

export function cleanEvent<T extends SentryEvent>(event: T): T {
  const request = event.request as Record<string, unknown> | undefined;
  for (const key of ["cookies", "data", "headers", "query_string"]) delete request?.[key];
  if (typeof request?.url === "string") request.url = request.url.split("?")[0];
  delete event.user;
  delete event.extra;
  delete event.breadcrumbs;
  return JSON.parse(JSON.stringify(event).replace(PHONE, "[phone]")) as T;
}

export const sentryOptions = (dsn: string) => ({
  dsn,
  environment: process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT || process.env.NODE_ENV,
  sendDefaultPii: false,
  tracesSampleRate: 0,
  maxBreadcrumbs: 0,
  beforeSend: <T extends SentryEvent>(event: T) => cleanEvent(event),
});
