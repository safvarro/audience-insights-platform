"use client";

import type { ICPData } from "@/types/api";

interface AnalyticsSectionProps {
  hasAudience: boolean;
  isLoading: boolean;
  selectedAudience: string;
  icpData: ICPData | undefined;
}

// eslint-disable-next-line @typescript-eslint/no-unused-vars
export function AnalyticsSection(_: AnalyticsSectionProps) {
  // Cards moved to OverviewSection
  return null;
}
