"use client";

import { useQuery, useQueries, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  getProspectsData,
  getSourceLeadsStatus,
  startSourceLeads,
  updateProspects,
  type ProspectFilters,
} from "@/lib/api";
import type { PipelineJob, ProspectData } from "@/types/api";

export const PROSPECTS_QUERY_KEYS = {
  prospects: ["prospects"] as const,
  sourceLeadsStatus: (jobId: string | null) =>
    ["source-leads-status", jobId] as const,
};

export function useProspectsData(filters?: ProspectFilters) {
  return useQuery({
    queryKey: ["prospects", filters] as const,
    queryFn: () => getProspectsData(filters),
  });
}

export function useMultiLocationProspects(groups: ProspectFilters[]) {
  const effectiveGroups = groups.length === 0 ? [{}] : groups;

  const results = useQueries({
    queries: effectiveGroups.map((g) => ({
      queryKey: ["prospects", g] as const,
      queryFn: () => getProspectsData(g),
    })),
  });

  const data = mergeAndDeduplicateProspects(results.map((r) => r.data));

  const isLoading = results.some((r) => r.isLoading);
  const error = results.find((r) => r.error)?.error ?? null;

  return { data, isLoading, error };
}

export type BulkActionType = "mark_contacted" | "unmark_contacted" | "delete";

interface BulkUpdateParams {
  prospectIds: number[];
  action: BulkActionType;
}

export function useBulkUpdateProspects() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ prospectIds, action }: BulkUpdateParams) => {
      const data =
        action === "mark_contacted"
          ? { is_contacted: true }
          : action === "unmark_contacted"
          ? { is_contacted: false }
          : { is_deleted: true };

      return updateProspects(prospectIds, data);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: PROSPECTS_QUERY_KEYS.prospects });
    },
  });
}

interface SourceNewLeadsParams {
  category: string;
  personaName: string;
  limit?: number;
}

export function useSourceNewLeads() {
  return useMutation({
    mutationFn: ({ category, personaName, limit }: SourceNewLeadsParams) => {
      return startSourceLeads(category, personaName, limit);
    },
  });
}

/**
 * Exponential backoff intervals for job status polling.
 * Starts fast (3s) for quick jobs, slows down to save Redis reads.
 * Sequence: 3s → 5s → 10s → 15s → 20s → 30s (cap)
 */
const BACKOFF_INTERVALS = [3_000, 5_000, 10_000, 15_000, 20_000, 30_000];

function getBackoffInterval(fetchCount: number): number {
  const idx = Math.min(fetchCount, BACKOFF_INTERVALS.length - 1);
  return BACKOFF_INTERVALS[idx];
}

export function useSourceLeadsStatus(jobId: string | null) {
  return useQuery<PipelineJob | null>({
    queryKey: PROSPECTS_QUERY_KEYS.sourceLeadsStatus(jobId),
    queryFn: () => (jobId ? getSourceLeadsStatus(jobId) : null),
    enabled: !!jobId,
    staleTime: 0,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (!status || status === "pending" || status === "processing") {
        return getBackoffInterval(query.state.dataUpdateCount);
      }
      return false;
    },
  });
}

export function mergeAndDeduplicateProspects(
  resultSets: (ProspectData[] | undefined)[]
): ProspectData[] {
  const seen = new Set<number>();
  const merged: ProspectData[] = [];
  for (const results of resultSets) {
    for (const item of results ?? []) {
      if (!seen.has(item.id)) {
        seen.add(item.id);
        merged.push(item);
      }
    }
  }
  return merged;
}
