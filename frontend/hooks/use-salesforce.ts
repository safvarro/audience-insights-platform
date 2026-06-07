"use client";

import type {
  SalesforceConnectionStatus,
  SalesforceDeleteResponse,
  SalesforcePushedLead,
  SalesforcePushHistoryRecord,
  SalesforcePushResponse,
  SalesforceSettings,
  SalesforceSyncEntry,
} from "@/types/salesforce";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo } from "react";
import { normalizePhoneNumber } from "@/lib/utils";

export const SALESFORCE_QUERY_KEYS = {
  salesforceStatus: ["salesforce-status"] as const,
  salesforcePushedLeads: ["salesforce-pushed-leads"] as const,
  salesforceSettings: ["salesforce-settings"] as const,
  salesforcePushHistory: ["salesforce-push-history"] as const,
  salesforceVerifyFields: ["salesforce-verify-fields"] as const,
};

export function useSalesforceStatus() {
  return useQuery<SalesforceConnectionStatus>({
    queryKey: SALESFORCE_QUERY_KEYS.salesforceStatus,
    queryFn: async () => {
      const response = await fetch("/api/integrations/salesforce/status", {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to fetch Salesforce status");
      return response.json();
    },
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchInterval: (query) => {
      const data = query.state.data;
      if (data?.fieldSetup?.status === "pending") return 3000;
      return false;
    },
  });
}

export function useSalesforceDisconnect() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      const response = await fetch("/api/integrations/salesforce/disconnect", {
        method: "POST",
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to disconnect Salesforce");
      return response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: SALESFORCE_QUERY_KEYS.salesforceStatus });
    },
  });
}

export function usePushToSalesforce() {
  const queryClient = useQueryClient();

  return useMutation<SalesforcePushResponse, Error, { prospectIds: number[] }>({
    mutationFn: async ({ prospectIds }) => {
      const response = await fetch("/api/integrations/salesforce/push-leads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ prospectIds }),
      });
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || "Failed to push leads to Salesforce");
      }
      return response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: SALESFORCE_QUERY_KEYS.salesforcePushedLeads });
    },
  });
}

export function useSalesforcePushedLeads(sfConnected: boolean) {
  return useQuery<SalesforcePushedLead[]>({
    queryKey: SALESFORCE_QUERY_KEYS.salesforcePushedLeads,
    queryFn: async () => {
      const response = await fetch("/api/integrations/salesforce/pushed-leads", {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to fetch pushed leads");
      return response.json();
    },
    staleTime: 2 * 60 * 1000,
    enabled: sfConnected,
  });
}

export function useSalesforceSettings() {
  return useQuery<SalesforceSettings>({
    queryKey: SALESFORCE_QUERY_KEYS.salesforceSettings,
    queryFn: async () => {
      const response = await fetch("/api/integrations/salesforce/settings", {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to fetch Salesforce settings");
      return response.json();
    },
    staleTime: 5 * 60 * 1000,
  });
}

export function usePushHistory() {
  return useQuery<SalesforcePushHistoryRecord[]>({
    queryKey: SALESFORCE_QUERY_KEYS.salesforcePushHistory,
    queryFn: async () => {
      const response = await fetch("/api/integrations/salesforce/push-history", {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to fetch push history");
      return response.json();
    },
    staleTime: 5 * 60 * 1000,
  });
}

export function useUpdateSalesforceSettings() {
  const queryClient = useQueryClient();

  return useMutation<SalesforceSettings, Error, { autoPush: boolean }>({
    mutationFn: async ({ autoPush }) => {
      const response = await fetch("/api/integrations/salesforce/settings", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ autoPush }),
      });
      if (!response.ok) throw new Error("Failed to update Salesforce settings");
      return response.json();
    },
    onSuccess: (data) => {
      queryClient.setQueryData(SALESFORCE_QUERY_KEYS.salesforceSettings, data);
    },
  });
}

export function useDeleteFromSalesforce() {
  const queryClient = useQueryClient();

  return useMutation<SalesforceDeleteResponse, Error, { salesforceIds: string[] }>({
    mutationFn: async ({ salesforceIds }) => {
      const response = await fetch("/api/integrations/salesforce/delete-leads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ salesforceIds }),
      });
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || "Failed to delete leads from Salesforce");
      }
      return response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: SALESFORCE_QUERY_KEYS.salesforcePushedLeads });
    },
  });
}

export function useRetryFieldCreation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      const response = await fetch("/api/integrations/salesforce/setup-fields", {
        method: "POST",
        credentials: "include",
      });
      if (!response.ok) {
        const error = await response.json().catch(() => ({})) as { error?: string };
        throw new Error(error.error || "Failed to retry field creation");
      }
      return response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: SALESFORCE_QUERY_KEYS.salesforceStatus,
      });
    },
  });
}

export function useVerifyFieldsPropagation(
  fieldStatus: import("@/types/salesforce").SalesforceFieldStatus | null | undefined,
) {
  const queryClient = useQueryClient();
  const isPropagating =
    fieldStatus?.status === "completed" &&
    fieldStatus?.fieldReady !== true &&
    !fieldStatus?.propagationTimedOut;

  return useQuery({
    queryKey: SALESFORCE_QUERY_KEYS.salesforceVerifyFields,
    queryFn: async () => {
      const response = await fetch("/api/integrations/salesforce/verify-fields", {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to verify fields");
      const data = await response.json() as { ready: boolean; timedOut?: boolean; missingFields: string[] };
      if (data.ready || data.timedOut) {
        // Propagation resolved — invalidate status so SalesforceCard reflects fieldReady: true
        queryClient.invalidateQueries({ queryKey: SALESFORCE_QUERY_KEYS.salesforceStatus });
      }
      return data;
    },
    enabled: isPropagating,
    refetchInterval: isPropagating ? 15000 : false,
    staleTime: 0, // Always re-fetch when interval fires
  });
}

export function buildNameSyncKey(
  lastName: string | null | undefined,
  firstName: string | null | undefined,
  company: string | null | undefined,
): string {
  return `name:${(lastName || "").toLowerCase()}|${(firstName || "").toLowerCase()}|${(company || "").toLowerCase()}`;
}

export function useSalesforceSyncMap() {
  const { data: sfStatus } = useSalesforceStatus();
  const isSalesforceConnected = sfStatus?.connected ?? false;
  const { data: pushedLeads } = useSalesforcePushedLeads(isSalesforceConnected);

  return useMemo(() => {
    if (!pushedLeads) return undefined;
    const map = new Map<string, SalesforceSyncEntry>();
    for (const lead of pushedLeads) {
      const key = lead.email
        ? lead.email.toLowerCase()
        : buildNameSyncKey(lead.lastName, lead.firstName, lead.company);
      if (!map.has(key)) {
        map.set(key, {
          salesforceId: lead.salesforceId,
          syncDate: lead.createdDate,
        });
      }

      // Also index by phone for phone-only leads
      if (lead.phone) {
        const normalizedPhone = normalizePhoneNumber(lead.phone);
        if (normalizedPhone && !lead.email) {
          map.set(normalizedPhone, {
            salesforceId: lead.salesforceId,
            syncDate: lead.createdDate,
          });
        }
      }
    }
    return map;
  }, [pushedLeads]);
}
