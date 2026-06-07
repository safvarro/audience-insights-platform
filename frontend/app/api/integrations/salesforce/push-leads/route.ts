import { NextRequest, NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { isValidDataSource } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { captureApiError } from "@/lib/sentry";
import {
  getSalesforceTokens,
  mapProspectToSalesforceLead,
  checkCustomFields,
  stripMissingCustomFields,
  pushLeadsBatch,
  buildPushResponse,
  detectDuplicates,
  mapProspectToEnrichmentPayload,
  enrichLeadsBatch,
} from "@/lib/salesforce";
import type { ProspectData } from "@/types/api";
import type { SalesforceLeadResult } from "@/types/salesforce";
import { resolveProspectContacts } from "@/lib/utils";

const EXTERNAL_API_BASE = process.env.EXTERNAL_API_BASE_URL!;

export async function POST(request: NextRequest) {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const dataSource = sessionClaims?.metadata?.dataSource;

  if (!dataSource || !isValidDataSource(dataSource)) {
    return NextResponse.json(
      { error: "No data source assigned to user" },
      { status: 403 },
    );
  }

  // Get Salesforce tokens
  const tokens = await getSalesforceTokens(userId);
  if (!tokens) {
    return NextResponse.json(
      { error: "Salesforce not connected. Please connect first." },
      { status: 400 },
    );
  }

  // Parse request body
  let prospectIds: number[];
  try {
    const body = await request.json();
    prospectIds = body.prospectIds;
    if (!Array.isArray(prospectIds) || prospectIds.length === 0) {
      return NextResponse.json(
        { error: "prospectIds must be a non-empty array" },
        { status: 400 },
      );
    }
  } catch {
    return NextResponse.json(
      { error: "Invalid request body" },
      { status: 400 },
    );
  }

  try {
    // Fetch prospects from Railway API
    const prospectsResponse = await backendFetch(
      `${EXTERNAL_API_BASE}/api/prospects?limit=1000000`,
      {
        headers: {
          "Content-Type": "application/json",
          "Data-Source": dataSource,
        },
      },
    );

    if (!prospectsResponse.ok) {
      return NextResponse.json(
        { error: "Failed to fetch prospects" },
        { status: 502 },
      );
    }

    const allProspects: ProspectData[] = await prospectsResponse.json();
    const prospectIdSet = new Set(prospectIds);
    const selectedProspects = allProspects.filter((p) =>
      prospectIdSet.has(p.id),
    );

    if (selectedProspects.length === 0) {
      return NextResponse.json(
        { error: "No matching prospects found" },
        { status: 404 },
      );
    }

    // Filter 1: Skip leads with no email AND no phone (VALD-02)
    // Must run BEFORE SOQL to reduce query volume
    const noContactSkipped: SalesforceLeadResult[] = selectedProspects
      .filter((p) => {
        const { emails, phones } = resolveProspectContacts(p);
        return emails.length === 0 && phones.length === 0;
      })
      .map((p) => ({
        prospectId: p.id,
        success: false,
        skipped: true,
        error: "No contact info",
      }));

    const contactableProspects = selectedProspects.filter((p) => {
      const { emails, phones } = resolveProspectContacts(p);
      return emails.length > 0 || phones.length > 0;
    });

    // Run duplicate detection on contactable leads (DUPL-01, DUPL-02)
    const duplicateCheckLeads = contactableProspects.map((p) => {
      const { emails, phones } = resolveProspectContacts(p);
      return {
        prospectId: p.id,
        email: emails[0],
        phone: phones[0],
      };
    });

    const duplicateMap = await detectDuplicates(
      userId,
      tokens,
      duplicateCheckLeads,
    );

    // Filter 2: Enrich detected duplicates (Phase 8)
    const enrichProspects = contactableProspects.filter((p) => duplicateMap.has(p.id));
    const newProspects = contactableProspects.filter(
      (p) => !duplicateMap.has(p.id),
    );

    // Map enrich prospects using the enrichment payload builder
    const enrichLeads = enrichProspects
      .filter((p) => p.last_name)
      .map((p) => mapProspectToEnrichmentPayload(p, dataSource));

    // Map prospects to Salesforce leads
    const mappedLeads = newProspects
      .filter((p) => p.last_name) // Skip leads without last_name
      .map((p) => mapProspectToSalesforceLead(p, dataSource));

    // Live describe to get fields that actually exist and are writable in this org.
    // Avoids stale cache issues — the Clerk metadata field status is for display only.
    const availableFields = await checkCustomFields(userId, tokens);

    // Track all removed fields across both enrichment and create batches
    let allRemovedFields: string[] = [];

    // Strip missing custom fields from enrichment payloads (same as creates)
    const processedEnrichLeads = enrichLeads.map((lead) => {
      const { stripped, removedFields } = stripMissingCustomFields(
        lead.payload as import("@/types/salesforce").SalesforceLeadPayload,
        availableFields,
      );
      if (removedFields.length > 0) {
        allRemovedFields = [...new Set([...allRemovedFields, ...removedFields])];
      }
      return { payload: stripped as Partial<import("@/types/salesforce").SalesforceLeadPayload>, prospectId: lead.prospectId };
    });

    // Execute enrichment batch
    const enrichResults = await enrichLeadsBatch(userId, tokens, processedEnrichLeads, duplicateMap);

    // Strip custom fields that aren't writable in this org (for create batch)
    const processedLeads = mappedLeads.map((lead) => {
      const { stripped, removedFields } = stripMissingCustomFields(
        lead.payload,
        availableFields,
      );
      if (removedFields.length > 0) {
        allRemovedFields = [
          ...new Set([...allRemovedFields, ...removedFields]),
        ];
      }
      return { payload: stripped, prospectId: lead.prospectId };
    });

    // Push to Salesforce
    const results = await pushLeadsBatch(userId, tokens, processedLeads);

    // Add skipped leads as failures (for creates)
    const lastNameSkipped: SalesforceLeadResult[] = newProspects
      .filter((p) => !p.last_name)
      .map((p) => ({
        prospectId: p.id,
        success: false,
        skipped: true,
        error: "Missing required field: last_name",
      }));

    // Add skipped enrichment leads (missing last_name)
    const enrichLastNameSkipped: SalesforceLeadResult[] = enrichProspects
      .filter((p) => !p.last_name)
      .map((p) => ({
        prospectId: p.id,
        success: false,
        skipped: true,
        error: "Missing required field: last_name",
      }));

    const allResults = [
      ...results,
      ...enrichResults,
      ...noContactSkipped,
      ...enrichLastNameSkipped,
      ...lastNameSkipped,
    ];
    const response = buildPushResponse(allResults, allRemovedFields);

    return NextResponse.json(response);
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/push-leads", method: "POST" });
    const message =
      error instanceof Error ? error.message : "Failed to push leads";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
