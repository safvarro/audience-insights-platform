"use client";

import { useEffect } from "react";
import * as Sentry from "@sentry/nextjs";
import { ErrorFallback } from "@/components/ui/error-fallback";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("App error:", error);
    Sentry.captureException(error);
  }, [error]);

  return (
    <ErrorFallback
      title="Something went wrong"
      description="An unexpected error occurred. Please try again or return to the home page."
      actions={[
        {
          label: "Try Again",
          variant: "default",
          onClick: () => reset(),
        },
        {
          label: "Go to Home",
          variant: "outline",
          onClick: () => {
            window.location.href = "/";
          },
        },
      ]}
    />
  );
}
