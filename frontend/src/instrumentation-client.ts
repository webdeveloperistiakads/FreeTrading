/** The browser: Sentry is downloaded and started only when NEXT_PUBLIC_SENTRY_DSN was set at build time. */
import { sentryOptions } from "@/lib/sentry-options";

const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;
if (dsn) void import("@sentry/nextjs").then((Sentry) => Sentry.init(sentryOptions(dsn)));
