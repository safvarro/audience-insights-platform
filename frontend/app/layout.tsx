import { Analytics } from "@vercel/analytics/react";
import { DevBanner } from "@/components/ui/dev-banner";
import { QueryProvider } from "@/components/providers/query-provider";
import { ClerkProvider } from "@clerk/nextjs";
import { config } from "@fortawesome/fontawesome-svg-core";
import "@fortawesome/fontawesome-svg-core/styles.css";
import type { Metadata } from "next";
import { Space_Grotesk } from "next/font/google";
import localFont from "next/font/local";
import { SentryUserIdentifier } from "@/components/providers/sentry-user-identifier";
import { Toaster } from "sonner";
import "./globals.css";

config.autoAddCss = false;

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-space-grotesk",
});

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

export const metadata: Metadata = {
  title: "Audience AI",
  description: "Using AI to Build a Smarter Funnel.",
  icons: {
    icon: "/icon.png",
    apple: "/apple-icon.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <ClerkProvider
      afterSignOutUrl="/"
      signInFallbackRedirectUrl="/provision"
      signUpFallbackRedirectUrl="/provision"
    >
      <html lang="en" className={`${sfProDisplay.variable} ${spaceGrotesk.variable}`}>
        <body className="antialiased">
          <DevBanner />
          <QueryProvider>{children}</QueryProvider>
          <Toaster position="bottom-right" richColors />
          <SentryUserIdentifier />
          <Analytics />
        </body>
      </html>
    </ClerkProvider>
  );
}
