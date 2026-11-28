/** The website's own server: report its errors to Sentry when SENTRY_DSN (or the public one) is set. */
import type { Instrumentation } from "next";
import { sentryOptions } from "@/lib/sentry-options";

const dsn = () => process.env.SENTRY_DSN || process.env.NEXT_PUBLIC_SENTRY_DSN || "";

export async function register() {
  if (!dsn()) return;
  const Sentry = await import("@sentry/nextjs");
  Sentry.init(sentryOptions(dsn()));
}

export const onRequestError: Instrumentation.onRequestError = async (...args) => {
  if (!dsn()) return;
  const Sentry = await import("@sentry/nextjs");
  Sentry.captureRequestError(...args);
};
