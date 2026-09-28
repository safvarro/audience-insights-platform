"use client";

import { useQuery } from "@tanstack/react-query";
import { getPipelineJobStatus } from "@/lib/api";
import type { PipelineJob, PipelineJobType } from "@/types/api";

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

export function usePipelineJobStatus(
  type: PipelineJobType,
  jobId: string | null,
) {
  return useQuery<PipelineJob | null>({
    queryKey: ["pipeline-job-status", type, jobId],
    queryFn: () => (jobId ? getPipelineJobStatus(type, jobId) : null),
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
