"use client";

import { useQuery, useQueries } from "@tanstack/react-query";
import {
  getCategories,
  getAudienceData,
  getCategoryMetadata,
  getICPData,
  getLeadsData,
  getPersonasData,
  getRevenueTrends,
} from "@/lib/api";
import type { TrendsGranularity } from "@/lib/api";

const QUERY_KEYS = {
  categories: ["categories"] as const,
  audience: (category?: string) => ["audience", category] as const,
  icp: (category: string, personaName?: string) =>
    ["icp", category, personaName] as const,
  leads: (category: string, limit: number) =>
    ["leads", category, limit] as const,
  personas: (segment: string) => ["personas", segment] as const,
  trends: (category: string, startDate: string, endDate: string, granularity: string, persona?: string) =>
    ["trends", category, startDate, endDate, granularity, persona] as const,
};

export function useCategories(options?: { refetchInterval?: number | false }) {
  return useQuery({
    queryKey: QUERY_KEYS.categories,
    queryFn: getCategories,
    refetchInterval: options?.refetchInterval,
  });
}

export function useAudienceData(category?: string) {
  return useQuery({
    queryKey: QUERY_KEYS.audience(category),
    queryFn: () => getAudienceData(category),
  });
}

export function useICPData(
  category: string | null,
  personaName: string | null = null,
) {
  return useQuery({
    queryKey: QUERY_KEYS.icp(category ?? "", personaName ?? undefined),
    queryFn: async () => {
      if (!category) {
        throw new Error("Category is required for ICP data");
      }
      return getICPData(category, personaName ?? undefined);
    },
    enabled: Boolean(category) && Boolean(personaName),
  });
}

export function useSegmentICPData(category: string | null) {
  return useQuery({
    queryKey: QUERY_KEYS.icp(category ?? ""),
    queryFn: async () => {
      if (!category) {
        throw new Error("Category is required");
      }
      return getICPData(category);
    },
    enabled: Boolean(category),
  });
}

export function useLeadsData(category: string | null, limit: number = 50) {
  return useQuery({
    queryKey: QUERY_KEYS.leads(category ?? "", limit),
    queryFn: async () => {
      if (!category) {
        throw new Error("Category is required for leads data");
      }
      return getLeadsData(category, limit);
    },
    enabled: Boolean(category),
  });
}

export function usePersonasData(segment: string | null) {
  return useQuery({
    queryKey: QUERY_KEYS.personas(segment ?? ""),
    queryFn: async () => {
      if (!segment) {
        throw new Error("Segment is required for personas data");
      }
      const response = await getPersonasData(segment);
      return response.personas;
    },
    enabled: Boolean(segment),
  });
}

export function useTrendsData(
  category: string | null,
  startDate: Date | undefined,
  endDate: Date | undefined,
  granularity: TrendsGranularity = "monthly",
  persona?: string,
) {
  const startStr = startDate?.toISOString().split("T")[0] ?? "";
  const endStr = endDate?.toISOString().split("T")[0] ?? "";

  return useQuery({
    queryKey: QUERY_KEYS.trends(category ?? "", startStr, endStr, granularity, persona),
    queryFn: () =>
      getRevenueTrends({
        category: category || undefined,
        startDate: startStr || undefined,
        endDate: endStr || undefined,
        granularity,
        persona,
      }),
    enabled: Boolean(category),
  });
}

export function usePerPersonaTrendsData(
  category: string | null,
  startDate: Date | undefined,
  endDate: Date | undefined,
  granularity: TrendsGranularity = "monthly",
  personaNames: string[],
) {
  const startStr = startDate?.toISOString().split("T")[0] ?? "";
  const endStr = endDate?.toISOString().split("T")[0] ?? "";

  return useQueries({
    queries: personaNames.map((persona) => ({
      queryKey: QUERY_KEYS.trends(category ?? "", startStr, endStr, granularity, persona),
      queryFn: () =>
        getRevenueTrends({
          category: category || undefined,
          startDate: startStr || undefined,
          endDate: endStr || undefined,
          granularity,
          persona,
        }),
      enabled: Boolean(category) && personaNames.length > 0,
    })),
    combine: (results) => {
      const isLoading = results.some((r) => r.isLoading);
      const allData = results.map((r, i) => ({
        persona: personaNames[i],
        trends: r.data?.trends ?? [],
      }));

      // Merge into single array: { period, "Persona A": revenue, "Persona B": revenue }
      const periodMap = new Map<string, Record<string, string | number>>();
      for (const { persona, trends } of allData) {
        for (const t of trends) {
          const existing = periodMap.get(t.period) || { period: t.period };
          existing[persona] = t.total_revenue;
          periodMap.set(t.period, existing);
        }
      }

      return {
        data: Array.from(periodMap.values()).sort((a, b) =>
          String(a.period).localeCompare(String(b.period)),
        ),
        isLoading,
      };
    },
  });
}

export function useCategoryMetadata() {
  return useQuery({
    queryKey: ["category-metadata"],
    queryFn: getCategoryMetadata,
  });
}

export function useAllCategoryPersonas(categories: string[]) {
  return useQueries({
    queries: categories.map((category) => ({
      queryKey: QUERY_KEYS.personas(category),
      queryFn: async () => {
        const response = await getPersonasData(category);
        return response.personas;
      },
    })),
    combine: (results) =>
      results.map((result, index) => ({
        category: categories[index],
        data: result.data,
        isLoading: result.isLoading,
        error: result.error,
      })),
  });
}
