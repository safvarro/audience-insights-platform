import * as Sentry from "@sentry/nextjs";

export function captureApiError(
  error: unknown,
  context: { route: string; method?: string }
) {
  console.error(`[${context.route}]`, error);
  Sentry.captureException(error, {
    tags: { route: context.route, method: context.method },
  });
}
