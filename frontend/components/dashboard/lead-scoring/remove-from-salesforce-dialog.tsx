"use client";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { PipelineStep } from "@/components/ui/pipeline-stepper";
import { PipelineStepper } from "@/components/ui/pipeline-stepper";
import { useDeleteFromSalesforce } from "@/hooks/use-salesforce";
import { useSimulatedSteps } from "@/hooks/use-simulated-steps";
import type { SalesforceDeleteResponse } from "@/types/salesforce";
import { ChevronDown, ChevronUp } from "lucide-react";
import { useCallback, useState } from "react";

const DELETE_STEPS: PipelineStep[] = [
  { label: "Connecting to Salesforce", description: "Authenticating with Salesforce" },
  { label: "Removing leads", description: "Deleting records from Salesforce" },
  { label: "Finalizing", description: "Confirming deletion" },
];

interface RemoveFromSalesforceDialogProps {
  salesforceIds: string[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function RemoveFromSalesforceDialog({
  salesforceIds,
  open,
  onOpenChange,
}: RemoveFromSalesforceDialogProps) {
  const [deleteResult, setDeleteResult] = useState<SalesforceDeleteResponse | null>(null);
  const [showErrors, setShowErrors] = useState(false);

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
    totalDuration: 8000,
    maxProgress: 85,
    stepThresholds: [0, 30, 70],
    completionDuration: 800,
  });

  const mutation = useDeleteFromSalesforce();

  const reset = useCallback(() => {
    resetSteps();
    setDeleteResult(null);
    setShowErrors(false);
    mutation.reset();
  }, [resetSteps, mutation]);

  const handleSubmit = useCallback(() => {
    if (salesforceIds.length === 0) return;

    start();
    setDeleteResult(null);

    mutation.mutate(
      { salesforceIds },
      {
        onSuccess: (data) => {
          setDeleteResult(data);
          if (data.failed > 0 && data.successful === 0) {
            completeError("All leads failed to be removed from Salesforce");
          } else {
            completeSuccess();
          }
        },
        onError: (error) => {
          completeError(error.message || "Failed to remove leads from Salesforce");
        },
      },
    );
  }, [salesforceIds, mutation, start, completeSuccess, completeError]);

  const handleOpenChange = useCallback(
    (nextOpen: boolean) => {
      if (phase === "running" && !nextOpen) return;
      if (!nextOpen) reset();
      onOpenChange(nextOpen);
    },
    [phase, reset, onOpenChange],
  );

  const handleDone = useCallback(() => {
    reset();
    onOpenChange(false);
  }, [reset, onOpenChange]);

  const handleTryAgain = useCallback(() => {
    reset();
  }, [reset]);

  const isRunning = phase === "running";
  const isIdle = phase === "idle";

  const getSuccessMessage = () => {
    if (!deleteResult) return "";
    if (deleteResult.failed === 0) {
      return `${deleteResult.successful} lead${deleteResult.successful === 1 ? "" : "s"} successfully removed from Salesforce.`;
    }
    return `${deleteResult.successful} removed, ${deleteResult.failed} failed.`;
  };

  const failedResults = deleteResult?.results.filter((r) => !r.success) || [];

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent showCloseButton={!isRunning}>
        <DialogHeader>
          <DialogTitle>
            {isIdle ? "Remove from Salesforce" : "Removing Leads from Salesforce"}
          </DialogTitle>
          <DialogDescription>
            {isIdle
              ? `Remove ${salesforceIds.length} lead${salesforceIds.length === 1 ? "" : "s"} from your Salesforce CRM.`
              : "Deleting lead records from Salesforce. This may take a moment."}
          </DialogDescription>
        </DialogHeader>

        {isIdle ? (
          <>
            <div className="py-2">
              <p className="text-sm text-muted-foreground">
                This will permanently delete the selected Lead records from Salesforce.
                This action cannot be undone.
              </p>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => onOpenChange(false)}>
                Cancel
              </Button>
              <Button variant="destructive" onClick={handleSubmit}>
                Remove {salesforceIds.length} Lead{salesforceIds.length === 1 ? "" : "s"}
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
              steps={DELETE_STEPS}
              successMessage={getSuccessMessage()}
            />

            {/* Failed leads details */}
            {(phase === "success" || phase === "error") && failedResults.length > 0 && (
              <div className="space-y-2">
                <button
                  onClick={() => setShowErrors(!showErrors)}
                  className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
                >
                  {showErrors ? (
                    <ChevronUp className="h-4 w-4" />
                  ) : (
                    <ChevronDown className="h-4 w-4" />
                  )}
                  {failedResults.length} failed removal{failedResults.length === 1 ? "" : "s"}
                </button>
                {showErrors && (
                  <div className="max-h-32 overflow-y-auto space-y-1 text-xs text-muted-foreground border rounded-md p-2">
                    {failedResults.map((r) => (
                      <p key={r.salesforceId}>
                        {r.salesforceId}: {r.error}
                      </p>
                    ))}
                  </div>
                )}
              </div>
            )}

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
