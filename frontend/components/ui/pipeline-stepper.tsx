"use client";

import { AlertCircle, Check, Loader2 } from "lucide-react";

export interface PipelineStep {
  label: string;
  description: string;
}

interface PipelineStepperProps {
  progress: number;
  currentStep: number;
  status: "running" | "success" | "error";
  errorMessage?: string;
  steps: PipelineStep[];
  successMessage?: string;
}

export function PipelineStepper({
  progress,
  currentStep,
  status,
  errorMessage,
  steps,
  successMessage = "Pipeline completed successfully!",
}: PipelineStepperProps) {
  const step = steps[currentStep];

  const barColor =
    status === "success"
      ? "bg-green-500"
      : status === "error"
        ? "bg-red-500"
        : "bg-orange-500";

  const trackColor =
    status === "error"
      ? "bg-red-100 dark:bg-red-950/30"
      : "bg-muted";

  return (
    <div className="space-y-4">
      {/* Progress bar */}
      <div className={`w-full h-2.5 rounded-full overflow-hidden ${trackColor}`}>
        <div
          className={`h-full rounded-full ${barColor}`}
          style={{
            width: `${Math.min(progress, 100)}%`,
            transition: "width 300ms ease",
          }}
        />
      </div>

      {/* Step label */}
      {status === "running" && step && (
        <div className="flex items-start gap-2.5">
          <Loader2 className="h-4 w-4 animate-spin text-primary mt-0.5 shrink-0" />
          <div>
            <p className="text-sm font-medium">{step.label}</p>
            <p className="text-xs text-muted-foreground">{step.description}</p>
          </div>
        </div>
      )}

      {/* Success message */}
      {status === "success" && (
        <div className="flex items-center gap-2 p-3 bg-green-50 text-green-700 rounded-md text-sm dark:bg-green-950/30 dark:text-green-400">
          <Check className="h-4 w-4 shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Error message */}
      {status === "error" && errorMessage && (
        <div className="flex items-center gap-2 p-3 bg-red-50 text-red-700 rounded-md text-sm dark:bg-red-950/30 dark:text-red-400">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
    </div>
  );
}
