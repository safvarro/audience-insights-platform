"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { usePushNotification } from "@/components/providers/push-notification-context";
import {
  PROSPECTS_QUERY_KEYS,
  useSourceLeadsStatus,
  useSourceNewLeads,
} from "@/hooks/use-prospects-data";
import {
  SALESFORCE_QUERY_KEYS,
  usePushToSalesforce,
  useSalesforceStatus,
  useSalesforceSettings,
} from "@/hooks/use-salesforce";
import type { PipelineJobStatus, ProspectData } from "@/types/api";
import type { SalesforcePushedLead, SalesforcePushResponse } from "@/types/salesforce";
import { resolveProspectContacts } from "@/lib/utils";

interface SourceLeadsVariables {
  category: string;
  personaName: string;
  limit?: number;
}

type AutoPushPhase = "idle" | "pending" | "done" | "error";

export function useSourceLeadsWithAutoPush() {
  const queryClient = useQueryClient();
  const mutation = useSourceNewLeads();
  const pushToSalesforce = usePushToSalesforce();
  const { data: sfStatus } = useSalesforceStatus();
  const { data: settings } = useSalesforceSettings();
  const { setLoading, showNotification } = usePushNotification();

  const [jobId, setJobId] = useState<string | null>(null);
  const [autoPushPhase, setAutoPushPhase] = useState<AutoPushPhase>("idle");
  const [autoPushResult, setAutoPushResult] = useState<SalesforcePushResponse | null>(null);

  const existingIdsRef = useRef<Set<number> | null>(null);
  const autoPushHandledRef = useRef<string | null>(null);

  const statusQuery = useSourceLeadsStatus(jobId);
  const jobStatus: PipelineJobStatus | undefined = statusQuery.data?.status;

  const isAutoPushEnabled = Boolean(settings?.autoPush && sfStatus?.connected);

  const mutate = useCallback(
    (
      variables: SourceLeadsVariables,
      options?: {
        onStarted?: (jobId: string) => void;
        onError?: (error: Error) => void;
      },
    ) => {
      existingIdsRef.current = new Set(
        (
          queryClient.getQueryData<ProspectData[]>(PROSPECTS_QUERY_KEYS.prospects) ||
          []
        ).map((p) => p.id),
      );
      setAutoPushResult(null);
      setAutoPushPhase("idle");
      autoPushHandledRef.current = null;

      mutation.mutate(variables, {
        onSuccess: (data) => {
          setJobId(data.jobId);
          options?.onStarted?.(data.jobId);

          // Direct-call mode: the start route already finished synchronously
          // and returned status:"done" without going through Redis/QStash.
          // Trigger the prospects invalidation immediately so the grid refreshes.
          if (data.status === "done") {
            queryClient.invalidateQueries({
              queryKey: PROSPECTS_QUERY_KEYS.prospects,
            });
          }
        },
        onError: options?.onError,
      });
    },
    [mutation, queryClient],
  );

  const reset = useCallback(() => {
    setJobId(null);
    setAutoPushResult(null);
    setAutoPushPhase("idle");
    existingIdsRef.current = null;
    autoPushHandledRef.current = null;
    mutation.reset();
  }, [mutation]);

  // When job transitions to done, invalidate prospects + run auto-push.
  // Each jobId gets handled exactly once (autoPushHandledRef).
  useEffect(() => {
    if (jobStatus !== "done" || !jobId) return;
    if (autoPushHandledRef.current === jobId) return;
    autoPushHandledRef.current = jobId;

    queryClient.invalidateQueries({ queryKey: PROSPECTS_QUERY_KEYS.prospects });

    if (!isAutoPushEnabled || !existingIdsRef.current) return;

    const snapshotIds = existingIdsRef.current;
    let cancelled = false;
    setAutoPushPhase("pending");

    (async () => {
      try {
        const updated = await queryClient.fetchQuery<ProspectData[]>({
          queryKey: PROSPECTS_QUERY_KEYS.prospects,
        });
        if (cancelled) return;

        const newIds = updated
          .filter((p) => !snapshotIds.has(p.id))
          .map((p) => p.id);

        if (newIds.length === 0) {
          setAutoPushPhase("idle");
          return;
        }

        setLoading(true);
        try {
          const result = await pushToSalesforce.mutateAsync({ prospectIds: newIds });
          if (cancelled) return;

          const successfulResults = result.results.filter(
            (r) => (r.success || r.enriched) && r.salesforceId,
          );
          if (successfulResults.length > 0) {
            const optimisticEntries = successfulResults.map(
              (r) => {
                const prospect = updated.find((p) => p.id === r.prospectId);
                if (!prospect) return null;
                const { emails, phones } = resolveProspectContacts(prospect);
                return {
                  salesforceId: r.salesforceId!,
                  email: emails[0] || null,
                  phone: phones[0] || null,
                  firstName: prospect.first_name || null,
                  lastName: prospect.last_name || null,
                  company: prospect.company_name || null,
                  createdDate: new Date().toISOString(),
                } satisfies SalesforcePushedLead;
              },
            ).filter((e): e is SalesforcePushedLead => e !== null);
            queryClient.setQueryData<SalesforcePushedLead[]>(
              SALESFORCE_QUERY_KEYS.salesforcePushedLeads,
              (old) => [...optimisticEntries, ...(old || [])],
            );
          }

          setAutoPushResult(result);
          setAutoPushPhase("done");
          showNotification(result, "Auto-push");

          fetch("/api/integrations/salesforce/push-history", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({
              trigger: "Auto-push",
              total: result.total,
              successful: result.successful,
              enriched: result.enriched,
              failed: result.failed,
              skipped: result.skipped,
            }),
          })
            .then(() => {
              queryClient.invalidateQueries({
                queryKey: SALESFORCE_QUERY_KEYS.salesforcePushHistory,
              });
            })
            .catch((err) => console.error("Failed to write push history:", err));
        } catch {
          if (cancelled) return;
          setAutoPushPhase("error");
          showNotification(
            {
              total: newIds.length,
              successful: 0,
              enriched: 0,
              failed: newIds.length,
              skipped: 0,
              results: [],
            },
            "Auto-push",
          );
        } finally {
          setLoading(false);
        }
      } catch {
        if (cancelled) return;
        setAutoPushPhase("error");
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [
    jobStatus,
    jobId,
    isAutoPushEnabled,
    queryClient,
    pushToSalesforce,
    setLoading,
    showNotification,
  ]);

  return {
    mutate,
    reset,
    jobId,
    status: jobStatus,
    count: statusQuery.data?.count,
    jobError: statusQuery.data?.error,
    startError: mutation.error,
    isStarting: mutation.isPending,
    isAutoPushEnabled,
    autoPushPhase,
    autoPushResult,
  };
}
