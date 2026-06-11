import * as Sentry from "@sentry/nextjs";

Sentry.init({
  dsn: process.env.NEXT_PUBLIC_SENTRY_DSN,
  environment: process.env.NEXT_PUBLIC_VERCEL_ENV || "development",

  // No performance tracing — Vercel Speed Insights covers this
  tracesSampleRate: 0,

  // No session replays — paid feature
  replaysSessionSampleRate: 0,
  replaysOnErrorSampleRate: 0,
});
