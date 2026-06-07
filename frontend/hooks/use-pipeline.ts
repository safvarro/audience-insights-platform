"use client";

import { useMutation } from "@tanstack/react-query";
import { runPipeline, runLeadScoringPipeline } from "@/lib/pipeline";
import type { StartPipelineResponse } from "@/types/api";

export function useRunPipeline() {
  return useMutation<StartPipelineResponse, Error, File>({
    mutationFn: (file: File) => runPipeline(file),
  });
}

export function useRunLeadScoringPipeline() {
  return useMutation<StartPipelineResponse, Error, File>({
    mutationFn: (file: File) => runLeadScoringPipeline(file),
  });
}
