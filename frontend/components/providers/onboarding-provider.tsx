"use client";

import "driver.js/dist/driver.css";
import "@/styles/onboarding.css";

export function OnboardingProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
