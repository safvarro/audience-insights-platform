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
import { useRunPipeline } from "@/hooks/use-pipeline";
import { usePipelineJobStatus } from "@/hooks/use-pipeline-job-status";
import { useSimulatedSteps } from "@/hooks/use-simulated-steps";
import { useQueryClient } from "@tanstack/react-query";
import { Upload } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

const AUDIENCE_STEPS: PipelineStep[] = [
  { label: "Uploading file", description: "Sending your CSV to the server" },
  { label: "Analyzing data", description: "AI is processing your dataset" },
  { label: "Enriching information", description: "Gathering additional data points" },
];

interface UploadPipelineDialogProps {
  onSuccess?: () => void;
}

export function UploadPipelineDialog({ onSuccess }: UploadPipelineDialogProps) {
  const [open, setOpen] = useState(false);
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
    stepThresholds: [0, 30, 60],
    completionDuration: 800,
  });

  const mutation = useRunPipeline();
  const { data: jobData } = usePipelineJobStatus("audiences", jobId);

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
        completeError(error.message || "Failed to start pipeline");
      },
    });
  }, [file, mutation, start, completeError]);

  // React to job status changes from polling
  useEffect(() => {
    if (!jobData) return;
    if (jobData.status === "done") {
      completeSuccess();
      queryClient.invalidateQueries({ queryKey: ["categories"] });
      queryClient.invalidateQueries({ queryKey: ["audience"] });
      queryClient.invalidateQueries({ queryKey: ["personas"] });
      queryClient.invalidateQueries({ queryKey: ["icp"] });
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["prospects"] });
      onSuccess?.();
    } else if (jobData.status === "error") {
      completeError(jobData.error || "Pipeline failed");
    }
  }, [jobData?.status, jobData?.error, completeSuccess, completeError, queryClient, onSuccess]);

  const handleOpenChange = useCallback(
    (nextOpen: boolean) => {
      if (phase === "running" && !nextOpen) return;
      if (!nextOpen) reset();
      setOpen(nextOpen);
    },
    [phase, reset],
  );

  const handleDone = useCallback(() => {
    reset();
    setOpen(false);
  }, [reset]);

  const handleTryAgain = useCallback(() => {
    reset();
  }, [reset]);

  const isRunning = phase === "running";
  const isIdle = phase === "idle";

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogTrigger asChild>
        <Button size="sm" className="gap-2">
          <Upload className="h-4 w-4" />
          Upload CSV
        </Button>
      </DialogTrigger>
      <DialogContent showCloseButton={!isRunning}>
        <DialogHeader>
          <DialogTitle>
            {isIdle ? "Upload Audience CSV" : "Processing Pipeline"}
          </DialogTitle>
          <DialogDescription>
            {isIdle
              ? "Upload a CSV file with your audience data to run the AI analysis pipeline."
              : "Your file is being processed. You can close this dialog — we'll email you when it's ready."}
          </DialogDescription>
        </DialogHeader>

        {isIdle ? (
          <>
            <FileUpload
              onFileSelect={setFile}
              onFileClear={() => setFile(null)}
            />
            <DialogFooter>
              <Button onClick={handleRunPipeline} disabled={!file}>
                Run Pipeline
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
              steps={AUDIENCE_STEPS}
              successMessage="Pipeline completed! Your audience data is ready."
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
