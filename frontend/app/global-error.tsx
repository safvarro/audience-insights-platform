"use client";

import { useEffect } from "react";
import * as Sentry from "@sentry/nextjs";
import localFont from "next/font/local";
import "@/app/globals.css";
import { ErrorFallback } from "@/components/ui/error-fallback";

const sfProDisplay = localFont({
  src: [
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYTHINITALIC.otf", weight: "100", style: "italic" },
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYULTRALIGHTITALIC.otf", weight: "200", style: "italic" },
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYLIGHTITALIC.otf", weight: "300", style: "italic" },
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYREGULAR.otf", weight: "400", style: "normal" },
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYMEDIUM.otf", weight: "500", style: "normal" },
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYSEMIBOLDITALIC.otf", weight: "600", style: "italic" },
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYBOLD.otf", weight: "700", style: "normal" },
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYHEAVYITALIC.otf", weight: "800", style: "italic" },
    { path: "../public/fonts/sf-pro-display/SFPRODISPLAYBLACKITALIC.otf", weight: "900", style: "italic" },
  ],
  variable: "--font-sf-pro-display",
});

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Global error:", error);
    Sentry.captureException(error);
  }, [error]);
  return (
    <html lang="en" className={sfProDisplay.variable}>
      <body className="antialiased">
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
      </body>
    </html>
  );
}
