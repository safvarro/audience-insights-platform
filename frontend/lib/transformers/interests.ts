import type { ICPData, DistributionItem } from "@/types/api";

export interface InterestWithPercent {
  name: string;
  percentage: string;
}

const SPORTS_INTERESTS = [
  "Golf",
  "Hockey",
  "Tennis",
  "Baseball",
  "Football",
  "Basketball",
  "Nascar",
  "Snow Skiing",
  "Motor Racing",
  "Fishing",
  "Hunting",
  "Boating Sailing",
  "Fitness",
  "Aerobics",
  "Walking",
];

export function isSportsInterest(name: string): boolean {
  return SPORTS_INTERESTS.includes(name);
}

export function extractTopInterests(
  icpData: ICPData | undefined,
  limit: number = 8,
): string[] {
  const interests = icpData?.enriched_insights?.interests?.top_interests;

  if (!interests) {
    return [];
  }

  return Object.entries(interests)
    .sort((a, b) => parseFloat(b[1].percentage) - parseFloat(a[1].percentage))
    .slice(0, limit)
    .map(([name]) => name);
}

export function extractTopInterestsWithPercent(
  icpData: ICPData | undefined,
  limit: number = 8,
): InterestWithPercent[] {
  const interests = icpData?.enriched_insights?.interests?.top_interests;

  if (!interests) {
    return [];
  }

  return Object.entries(interests)
    .filter(([name]) => !isSportsInterest(name))
    .sort((a, b) => parseFloat(b[1].percentage) - parseFloat(a[1].percentage))
    .slice(0, limit)
    .map(([name, data]) => ({ name, percentage: data.percentage }));
}

export function extractSportsInterests(
  icpData: ICPData | undefined,
  limit: number = 8,
): InterestWithPercent[] {
  const sportsAffinity = icpData?.sports_affinity;

  if (!sportsAffinity) {
    return [];
  }

  return Object.entries(sportsAffinity)
    .sort((a, b) => parseFloat(b[1]) - parseFloat(a[1]))
    .slice(0, limit)
    .map(([name, percentage]) => ({ name, percentage }));
}

export function sortDistributionByPercentage(
  distribution: Record<string, DistributionItem> | undefined,
  limit?: number,
): Array<[string, DistributionItem]> {
  if (!distribution) {
    return [];
  }

  const sorted = Object.entries(distribution).sort(
    (a, b) => parseFloat(b[1].percentage) - parseFloat(a[1].percentage),
  );

  return limit ? sorted.slice(0, limit) : sorted;
}
