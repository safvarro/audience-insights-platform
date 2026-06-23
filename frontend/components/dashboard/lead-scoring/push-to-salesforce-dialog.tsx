"use client";

import { useState, useCallback } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { PipelineStepper } from "@/components/ui/pipeline-stepper";
import type { PipelineStep } from "@/components/ui/pipeline-stepper";
import { usePushToSalesforce } from "@/hooks/use-salesforce";
import { useSimulatedSteps } from "@/hooks/use-simulated-steps";
import type { SalesforcePushResponse } from "@/types/salesforce";
import { AlertCircle, ChevronDown, ChevronUp } from "lucide-react";

const PUSH_STEPS: PipelineStep[] = [
  { label: "Preparing lead data", description: "Validating and mapping fields" },
  { label: "Connecting to Salesforce", description: "Authenticating with Salesforce" },
  { label: "Pushing leads", description: "Creating records in Salesforce" },
];

interface PushToSalesforceDialogProps {
  prospectIds: number[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function PushToSalesforceDialog({
  prospectIds,
  open,
  onOpenChange,
}: PushToSalesforceDialogProps) {
  const [pushResult, setPushResult] = useState<SalesforcePushResponse | null>(null);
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
    totalDuration: 10000,
    maxProgress: 85,
    stepThresholds: [0, 25, 55],
    completionDuration: 800,
  });

  const mutation = usePushToSalesforce();

  const writeHistory = useCallback((data: SalesforcePushResponse) => {
    fetch("/api/integrations/salesforce/push-history", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        trigger: "Manual",
        total: data.total,
        successful: data.successful,
        enriched: data.enriched,
        failed: data.failed,
        skipped: data.skipped,
      }),
    }).catch((err) => console.error("Failed to write push history:", err));
  }, []);

  const reset = useCallback(() => {
    resetSteps();
    setPushResult(null);
    setShowErrors(false);
    mutation.reset();
  }, [resetSteps, mutation]);

  const handleSubmit = useCallback(() => {
    if (prospectIds.length === 0) return;

    start();
    setPushResult(null);

    mutation.mutate(
      { prospectIds },
      {
        onSuccess: (data) => {
          setPushResult(data);
          writeHistory(data);
          if (data.failed > 0 && data.successful === 0 && data.skipped === 0) {
            completeError("All leads failed to push to Salesforce");
          } else {
            completeSuccess();
          }
        },
        onError: (error) => {
          completeError(error.message || "Failed to push leads to Salesforce");
        },
      },
    );
  }, [prospectIds, mutation, start, completeSuccess, completeError]);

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
    if (!pushResult) return "";
    if (pushResult.successful === 0 && pushResult.skipped > 0 && pushResult.failed === 0) {
      return "All leads already exist in Salesforce.";
    }
    const parts: string[] = [];
    if (pushResult.successful > 0) parts.push(`${pushResult.successful} new ${pushResult.successful === 1 ? "lead" : "leads"} created in Salesforce`);
    if (pushResult.skipped > 0) parts.push(`${pushResult.skipped} skipped (already in Salesforce)`);
    if (pushResult.failed > 0) parts.push(`${pushResult.failed} failed`);
    if (pushResult.enriched > 0) {
      parts.push(`${pushResult.enriched} ${pushResult.enriched === 1 ? "lead" : "leads"} enriched in Salesforce`);
    }
    return parts.join(", ") + ".";
  };

  const failedResults = pushResult?.results.filter((r) => !r.success && !r.skipped) || [];

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent showCloseButton={!isRunning}>
        <DialogHeader>
          <DialogTitle>
            {isIdle ? "Send to Salesforce" : "Pushing Leads to Salesforce"}
          </DialogTitle>
          <DialogDescription>
            {isIdle
              ? `Push ${prospectIds.length} lead${prospectIds.length === 1 ? "" : "s"} to your Salesforce CRM.`
              : "Syncing lead data with Salesforce. This may take a moment."}
          </DialogDescription>
        </DialogHeader>

        {isIdle ? (
          <>
            <div className="py-2 space-y-2">
              <p className="text-sm text-muted-foreground">
                This will create new Lead records in Salesforce with enriched data including
                scores, messaging analysis, and contact information.
              </p>
              <p className="text-sm text-muted-foreground">
                Leads that already exist in Salesforce will be automatically skipped.
              </p>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => onOpenChange(false)}>
                Cancel
              </Button>
              <Button onClick={handleSubmit}>
                Push {prospectIds.length} Lead{prospectIds.length === 1 ? "" : "s"}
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
              steps={PUSH_STEPS}
              successMessage={getSuccessMessage()}
            />

            {/* Custom fields warning */}
            {phase === "success" && pushResult?.customFieldsWarning && (
              <div className="flex items-start gap-2 p-3 bg-amber-50 text-amber-700 rounded-md text-sm">
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{pushResult.customFieldsWarning}</span>
              </div>
            )}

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
                  {failedResults.length} failed lead{failedResults.length === 1 ? "" : "s"}
                </button>
                {showErrors && (
                  <div className="max-h-32 overflow-y-auto space-y-1 text-xs text-muted-foreground border rounded-md p-2">
                    {failedResults.map((r) => (
                      <p key={r.prospectId}>
                        Prospect #{r.prospectId}: {r.error}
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
