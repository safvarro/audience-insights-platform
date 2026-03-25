"use client";

import { useSalesforceStatus, useVerifyFieldsPropagation } from "@/hooks/use-salesforce";

/**
 * Invisible component mounted in the dashboard layout.
 * Keeps the Salesforce field propagation poll running across all dashboard pages,
 * not just /integrations. Renders nothing.
 */
export function SalesforceFieldWatcher() {
  const { data: status } = useSalesforceStatus();
  useVerifyFieldsPropagation(status?.fieldSetup);
  return null;
}
