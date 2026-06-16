import type { ICPData } from "@/types/api";

export interface AgeDataPoint {
  ageGroup: string;
  percentage: number;
}

export interface GenderDataPoint {
  gender: string;
  percentage: number;
}

/**
 * Extracts and sorts age distribution data.
 * Age ranges are sorted numerically (lowest to highest), with "Others" at the end.
 */
export function transformAgeDistribution(
  icpData: ICPData | undefined,
): AgeDataPoint[] | null {
  if (!icpData?.enriched_insights?.demographics?.age_insights?.by_age_category) {
    return null;
  }

  const { by_age_category } = icpData.enriched_insights.demographics.age_insights;

  const ageGroups = Object.entries(by_age_category).map(([key, value]) => ({
    ageGroup: formatAgeGroupLabel(key),
    percentage: parseFloat(value.percentage),
  }));

  return sortAgeRanges(ageGroups);
}

/**
 * Extracts gender distribution data.
 */
export function transformGenderDistribution(
  icpData: ICPData | undefined,
): GenderDataPoint[] | null {
  if (!icpData?.enriched_insights?.demographics?.gender_distribution) {
    return null;
  }

  const { gender_distribution } = icpData.enriched_insights.demographics;

  return Object.entries(gender_distribution).map(([gender, data]) => ({
    gender,
    percentage: parseFloat(data.percentage),
  }));
}

/**
 * Sorts age ranges numerically by the starting number in ascending order (youngest first).
 * Non-numeric groups (e.g., "Others", "Unknown") are placed at the end.
 */
function sortAgeRanges(data: AgeDataPoint[]): AgeDataPoint[] {
  return [...data].sort((a, b) => {
    const aStart = parseAgeRangeStart(a.ageGroup);
    const bStart = parseAgeRangeStart(b.ageGroup);

    // Non-numeric groups go to the end
    if (aStart === null && bStart === null) return 0;
    if (aStart === null) return 1;
    if (bStart === null) return -1;

    // Ascending order: youngest (smallest number) first
    return aStart - bStart;
  });
}

/**
 * Parses the starting number from an age range string.
 * Returns null for non-numeric groups.
 */
function parseAgeRangeStart(ageGroup: string): number | null {
  const match = ageGroup.match(/(\d+)/);
  return match ? parseInt(match[1], 10) : null;
}

function formatAgeGroupLabel(label: string): string {
  return label.replace(/[()]/g, "");
}
