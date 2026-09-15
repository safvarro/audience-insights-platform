"use client";

import * as Sentry from "@sentry/nextjs";
import { ErrorFallback } from "@/components/ui/error-fallback";
import { useEffect } from "react";

export default function DashboardError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Dashboard error:", error);
    Sentry.captureException(error);
  }, [error]);

  return (
    <ErrorFallback
      title="Dashboard Error"
      description="Something went wrong while loading this page. Your dashboard sidebar is still available for navigation."
      actions={[
        {
          label: "Try Again",
          variant: "default",
          onClick: () => reset(),
        },
        {
          label: "Go to Dashboard",
          variant: "outline",
          onClick: () => {
            window.location.href = "/dashboard";
          },
        },
        {
          label: "Contact Support",
          variant: "ghost",
          href: "#",
        },
      ]}
    />
  );
}
