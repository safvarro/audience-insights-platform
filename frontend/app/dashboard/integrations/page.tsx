"use client";

import { SalesforceCard } from "@/components/dashboard/integrations/salesforce-card";
import { ComingSoonCard } from "@/components/dashboard/integrations/coming-soon-card";
import { INTEGRATIONS } from "@/components/dashboard/integrations/integrations.config";
import { useSearchParams } from "next/navigation";
import { useUser } from "@clerk/nextjs";
import { useState, Suspense, useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { SALESFORCE_QUERY_KEYS } from "@/hooks/use-salesforce";

function IntegrationsPageContent() {
  const searchParams = useSearchParams();
  const { user } = useUser();
  const dataSource = user?.publicMetadata?.dataSource;
  const [dismissed, setDismissed] = useState(false);
  const queryClient = useQueryClient();
  const isOAuthCallback = searchParams.get("connected") === "salesforce";

  useEffect(() => {
    if (isOAuthCallback) {
      queryClient.invalidateQueries({ queryKey: SALESFORCE_QUERY_KEYS.salesforceStatus });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Run once on mount — isOAuthCallback is stable at mount time

  const showSuccess =
    searchParams.get("connected") === "salesforce" && !dismissed;

  return (
    <div className="px-4 xl:px-6 2xl:px-8 py-4 xl:py-6">
      <div className="mb-6">
        <h1 className="text-2xl 2xl:text-3xl font-semibold">
          Link Integrations
        </h1>
        <p className="text-muted-foreground mt-1">
          Connect your CRM and external tools to sync lead data automatically
        </p>
      </div>

      {showSuccess && (
        <div className="mb-6 p-4 bg-green-50 border border-green-200 rounded-md text-green-700 text-sm flex items-center justify-between">
          <span>
            Salesforce connected successfully! You can now push leads directly
            from the Leads page.
          </span>
          <button
            onClick={() => setDismissed(true)}
            className="text-green-500 hover:text-green-700 ml-4 text-lg leading-none"
          >
            &times;
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <SalesforceCard />
        <ComingSoonCard config={INTEGRATIONS.email} />
        <ComingSoonCard config={INTEGRATIONS.meta} />
        <ComingSoonCard config={INTEGRATIONS.hubspot} />
        <ComingSoonCard config={INTEGRATIONS.mcp} />
        <ComingSoonCard config={INTEGRATIONS.restApi} />
      </div>
    </div>
  );
}

export default function IntegrationsPage() {
  return (
    <Suspense fallback={<div className="px-4 xl:px-6 2xl:px-8 py-4 xl:py-6">Loading...</div>}>
      <IntegrationsPageContent />
    </Suspense>
  );
}
