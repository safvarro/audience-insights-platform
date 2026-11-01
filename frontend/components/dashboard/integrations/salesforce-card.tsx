"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Loader2, CheckCircle, AlertCircle } from "lucide-react";
import {
  useSalesforceStatus,
  useSalesforceDisconnect,
  useSalesforceSettings,
  useUpdateSalesforceSettings,
  useRetryFieldCreation,
  useVerifyFieldsPropagation,
} from "@/hooks/use-salesforce";
import { IntegrationCard } from "./integration-card";
import { INTEGRATIONS } from "./integrations.config";

const config = INTEGRATIONS.salesforce;

export function SalesforceCard() {
  const { data: status, isLoading } = useSalesforceStatus();
  const disconnectMutation = useSalesforceDisconnect();
  const { data: settings } = useSalesforceSettings();
  const updateSettings = useUpdateSalesforceSettings();
  const retryMutation = useRetryFieldCreation();

  // Poll for field propagation when status=completed but fieldReady=false
  useVerifyFieldsPropagation(status?.fieldSetup);

  if (isLoading) {
    return <IntegrationCard config={config} status="loading" />;
  }

  if (status?.connected) {
    const fieldSetup = status.fieldSetup;

    return (
      <IntegrationCard
        config={config}
        status="connected"
        footerContent={
          <Button
            variant="ghost"
            size="sm"
            className="w-full"
            onClick={() => disconnectMutation.mutate()}
            disabled={disconnectMutation.isPending}
          >
            {disconnectMutation.isPending && (
              <Loader2 className="h-4 w-4 animate-spin mr-2" />
            )}
            Disconnect
          </Button>
        }
      >
        <div className="flex items-center justify-between gap-4 w-full text-left">
          <div className="space-y-0.5">
            <p className="text-sm font-medium">Automatic Push</p>
            <p className="text-xs text-muted-foreground">
              Auto-push sourced leads
            </p>
          </div>
          <Switch
            checked={settings?.autoPush ?? true}
            onCheckedChange={(checked) =>
              updateSettings.mutate({ autoPush: checked })
            }
            disabled={updateSettings.isPending}
          />
        </div>

        {/* Field setup status */}
        {fieldSetup && (
          <div className="pt-4 border-t w-full">
            {fieldSetup.status === "pending" && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                Setting up custom fields...
              </div>
            )}

            {fieldSetup.status === "completed" && fieldSetup.fieldReady === false && !fieldSetup.propagationTimedOut && (
              <div className="flex items-center gap-2 text-sm text-amber-600">
                <Loader2 className="h-4 w-4 animate-spin" />
                Validating Salesforce integration...
                <span className="text-muted-foreground">(may take up to 30 min)</span>
              </div>
            )}

            {fieldSetup.status === "completed" && fieldSetup.propagationTimedOut && (
              <div className="flex flex-col gap-2">
                <div className="flex items-center gap-2 text-sm text-amber-600">
                  <AlertCircle className="h-4 w-4" />
                  Fields may not be fully synced. Try re-syncing.
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => retryMutation.mutate()}
                  disabled={retryMutation.isPending}
                  className="text-xs h-auto py-0.5 px-2 w-fit"
                >
                  {retryMutation.isPending ? <Loader2 className="h-3 w-3 animate-spin" /> : "Re-sync"}
                </Button>
              </div>
            )}

            {fieldSetup.status === "completed" && fieldSetup.fieldReady === true && (
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-sm text-green-600">
                  <CheckCircle className="h-4 w-4" />
                  {fieldSetup.total ?? 10} fields ready
                  {fieldSetup.existed != null && fieldSetup.existed > 0 &&
                    ` (${fieldSetup.existed} already existed)`}
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => retryMutation.mutate()}
                  disabled={retryMutation.isPending}
                  className="text-xs text-muted-foreground h-auto py-0.5 px-2"
                >
                  {retryMutation.isPending ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : (
                    "Re-sync"
                  )}
                </Button>
              </div>
            )}

            {/* Legacy connections (fieldReady undefined) - treat as ready */}
            {fieldSetup.status === "completed" && fieldSetup.fieldReady === undefined && (
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-sm text-green-600">
                  <CheckCircle className="h-4 w-4" />
                  {fieldSetup.total ?? 10} fields ready
                  {fieldSetup.existed != null && fieldSetup.existed > 0 &&
                    ` (${fieldSetup.existed} already existed)`}
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => retryMutation.mutate()}
                  disabled={retryMutation.isPending}
                  className="text-xs text-muted-foreground h-auto py-0.5 px-2"
                >
                  {retryMutation.isPending ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : (
                    "Re-sync"
                  )}
                </Button>
              </div>
            )}

            {(fieldSetup.status === "partial" || fieldSetup.status === "failed") && (
              <Alert variant="destructive" className="text-sm">
                <AlertCircle className="h-4 w-4" />
                <AlertTitle>Field setup incomplete</AlertTitle>
                <AlertDescription>
                  {fieldSetup.failed != null && fieldSetup.failed > 0 && (
                    <span>{fieldSetup.failed} field{fieldSetup.failed !== 1 ? "s" : ""} could not be created. </span>
                  )}
                  {fieldSetup.error?.includes("INSUFFICIENT_ACCESS")
                    ? "Admin permissions required. Contact your Salesforce admin to grant 'Customize Application' permission."
                    : "Please retry or contact support if the issue persists."}
                </AlertDescription>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => retryMutation.mutate()}
                  disabled={retryMutation.isPending}
                  className="mt-2"
                >
                  {retryMutation.isPending && (
                    <Loader2 className="h-4 w-4 animate-spin mr-2" />
                  )}
                  Retry
                </Button>
              </Alert>
            )}
          </div>
        )}

        {/* Push history link — visible only when connected */}
        <div className="pt-3 w-full">
          <Link
            href="/dashboard/integrations/history"
            className="text-sm text-muted-foreground hover:text-foreground transition-colors"
          >
            View push history →
          </Link>
        </div>
      </IntegrationCard>
    );
  }

  return (
    <IntegrationCard
      config={config}
      status="disconnected"
      footerContent={
        <Button variant="outline" size="sm" className="w-full" asChild>
          <a href={config.authUrl}>Connect to Salesforce</a>
        </Button>
      }
    />
  );
}
