"use client";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { FileUpload } from "@/components/ui/file-upload";
import type { PipelineStep } from "@/components/ui/pipeline-stepper";
import { PipelineStepper } from "@/components/ui/pipeline-stepper";
import { useRunLeadScoringPipeline } from "@/hooks/use-pipeline";
import { usePipelineJobStatus } from "@/hooks/use-pipeline-job-status";
import { useSimulatedSteps } from "@/hooks/use-simulated-steps";
import { useQueryClient } from "@tanstack/react-query";
import { Upload } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

const LEAD_SCORING_STEPS: PipelineStep[] = [
  { label: "Uploading leads for scoring", description: "Sending your CSV to the server" },
  { label: "Analyzing data", description: "AI is processing your leads" },
  { label: "Enriching information", description: "Gathering additional data points" },
  { label: "Applying scoring model", description: "Calculating lead scores (0-100)" },
];

interface UploadLeadScoringDialogProps {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}

export function UploadLeadScoringDialog({
  open: externalOpen,
  onOpenChange: externalOnOpenChange,
}: UploadLeadScoringDialogProps = {}) {
  const [internalOpen, setInternalOpen] = useState(false);
  const isControlled = externalOpen !== undefined;
  const open = isControlled ? externalOpen : internalOpen;
  const setOpen = isControlled ? externalOnOpenChange! : setInternalOpen;
  const [file, setFile] = useState<File | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const {
    progress,
    currentStep,
    phase,
    errorMessage,
    start,
    completeSuccess,
    completeError,
    reset: resetSteps,
  } = useSimulatedSteps({
    totalDuration: 180_000,
    maxProgress: 85,
    stepThresholds: [0, 20, 50, 75],
    completionDuration: 800,
  });

  const mutation = useRunLeadScoringPipeline();
  const { data: jobData } = usePipelineJobStatus("lead-scoring", jobId);

  const reset = useCallback(() => {
    resetSteps();
    setFile(null);
    setJobId(null);
    mutation.reset();
  }, [resetSteps, mutation]);

  const handleRunPipeline = useCallback(() => {
    if (!file) return;

    start();

    mutation.mutate(file, {
      onSuccess: (data) => {
        setJobId(data.jobId);
      },
      onError: (error) => {
        completeError(error.message || "Failed to start scoring");
      },
    });
  }, [file, mutation, start, completeError]);

  // React to job status changes from polling
  useEffect(() => {
    if (!jobData) return;
    if (jobData.status === "done") {
      completeSuccess();
      queryClient.invalidateQueries({ queryKey: ["prospects"] });
      queryClient.invalidateQueries({ queryKey: ["categories"] });
    } else if (jobData.status === "error") {
      completeError(jobData.error || "Scoring failed");
    }
  }, [jobData?.status, jobData?.error, completeSuccess, completeError, queryClient]);

  const handleOpenChange = useCallback(
    (nextOpen: boolean) => {
      if (phase === "running" && !nextOpen) return;
      if (!nextOpen) reset();
      setOpen(nextOpen);
    },
    [phase, reset, setOpen],
  );

  const handleDone = useCallback(() => {
    reset();
    setOpen(false);
  }, [reset, setOpen]);

  const handleTryAgain = useCallback(() => {
    reset();
  }, [reset]);

  const isRunning = phase === "running";
  const isIdle = phase === "idle";

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      {!isControlled && (
        <DialogTrigger asChild>
          <Button size="sm" className="gap-2">
            <Upload className="h-4 w-4" />
            Upload CSV
          </Button>
        </DialogTrigger>
      )}
      <DialogContent showCloseButton={!isRunning}>
        <DialogHeader>
          <DialogTitle>
            {isIdle ? "Upload Leads CSV" : "Scoring Leads"}
          </DialogTitle>
          <DialogDescription>
            {isIdle
              ? "Upload a CSV file with your leads data to run the AI scoring pipeline."
              : "Your leads are being scored. This may take a few minutes."}
          </DialogDescription>
        </DialogHeader>

        {isIdle ? (
          <>
            <FileUpload
              onFileSelect={setFile}
              onFileClear={() => setFile(null)}
            />
            <DialogFooter>
              <Button
                onClick={handleRunPipeline}
                disabled={!file}
              >
                Score Leads
              </Button>
            </DialogFooter>
          </>
        ) : (
          <>
            <PipelineStepper
              progress={progress}
              currentStep={currentStep}
              status={
                phase === "success"
                  ? "success"
                  : phase === "error"
                    ? "error"
                    : "running"
              }
              errorMessage={errorMessage}
              steps={LEAD_SCORING_STEPS}
              successMessage={
                jobData?.count
                  ? `Scoring completed! ${jobData.count} leads scored.`
                  : "Scoring completed! Your leads are ready with scores."
              }
            />
            <DialogFooter>
              {phase === "success" && (
                <Button onClick={handleDone}>Done</Button>
              )}
              {phase === "error" && (
                <div className="flex gap-2 w-full sm:w-auto">
                  <Button variant="outline" onClick={handleDone}>
                    Close
                  </Button>
                  <Button onClick={handleTryAgain}>Try Again</Button>
                </div>
              )}
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
