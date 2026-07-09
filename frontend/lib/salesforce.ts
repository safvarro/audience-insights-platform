import { resolveProspectContacts, normalizePhoneNumber } from "@/lib/utils";
import type { ProspectData } from "@/types/api";
import type {
  SalesforceDeleteResult,
  SalesforceLeadPayload,
  SalesforceLeadResult,
  SalesforcePushedLead,
  SalesforcePushResponse,
  SalesforceTokens,
  FieldCreationResult,
  FieldCreationResponse,
  SalesforceFieldStatus,
} from "@/types/salesforce";
import { clerkClient } from "@clerk/nextjs/server";

const SF_API_VERSION = process.env.SALESFORCE_API_VERSION || "v62.0";

export function validateSalesforceInstanceUrl(url: string): void {
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "https:") {
      throw new Error("Instance URL must use HTTPS");
    }
    if (
      !parsed.hostname.endsWith(".salesforce.com") &&
      !parsed.hostname.endsWith(".force.com")
    ) {
      throw new Error("Instance URL must be a Salesforce domain");
    }
  } catch (e) {
    if (e instanceof Error && e.message.startsWith("Instance URL")) throw e;
    throw new Error(`Invalid Salesforce instance URL: ${url}`);
  }
}

// --- Token Management ---

export async function getSalesforceTokens(
  userId: string,
): Promise<SalesforceTokens | null> {
  const client = await clerkClient();
  const user = await client.users.getUser(userId);
  const tokens = user.privateMetadata?.salesforceTokens as
    | SalesforceTokens
    | undefined;
  return tokens || null;
}

export async function storeSalesforceTokens(
  userId: string,
  tokens: SalesforceTokens,
): Promise<void> {
  const client = await clerkClient();
  await client.users.updateUserMetadata(userId, {
    privateMetadata: {
      salesforceTokens: tokens,
      salesforceConnectedAt: new Date().toISOString(),
    },
  });
}

export async function getSalesforceFieldStatus(
  userId: string,
): Promise<SalesforceFieldStatus | null> {
  const client = await clerkClient();
  const user = await client.users.getUser(userId);
  const status = user.privateMetadata?.salesforceFieldStatus as
    | SalesforceFieldStatus
    | undefined;
  return status || null;
}

export async function removeSalesforceTokens(
  userId: string,
): Promise<void> {
  const client = await clerkClient();
  await client.users.updateUserMetadata(userId, {
    privateMetadata: {
      salesforceTokens: null,
      salesforceConnectedAt: null,
    },
  });
}

// --- Token Refresh ---

export async function refreshAccessToken(
  userId: string,
  tokens: SalesforceTokens,
): Promise<SalesforceTokens> {
  const response = await fetch(
    "https://login.salesforce.com/services/oauth2/token",
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "refresh_token",
        client_id: process.env.SALESFORCE_CLIENT_ID!,
        client_secret: process.env.SALESFORCE_CLIENT_SECRET!,
        refresh_token: tokens.refresh_token,
      }),
    },
  );

  if (!response.ok) {
    const error = await response.text();
    throw new Error(`Failed to refresh Salesforce token: ${error}`);
  }

  const data = await response.json();
  validateSalesforceInstanceUrl(data.instance_url);

  const newTokens: SalesforceTokens = {
    access_token: data.access_token,
    refresh_token: tokens.refresh_token, // Refresh token doesn't change
    instance_url: data.instance_url,
    issued_at: data.issued_at,
  };

  await storeSalesforceTokens(userId, newTokens);
  return newTokens;
}

// --- Authenticated Requests ---

export async function salesforceRequest<T>(
  userId: string,
  tokens: SalesforceTokens,
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const url = `${tokens.instance_url}/services/data/${SF_API_VERSION}${path}`;

  const doFetch = async (accessToken: string) => {
    const response = await fetch(url, {
      ...options,
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
        ...options.headers,
      },
    });
    return response;
  };

  let response = await doFetch(tokens.access_token);

  // Auto-refresh on 401
  if (response.status === 401) {
    const newTokens = await refreshAccessToken(userId, tokens);
    response = await doFetch(newTokens.access_token);
  }

  if (!response.ok) {
    const errorBody = await response.text();
    throw new Error(
      `Salesforce API error (${response.status}): ${errorBody}`,
    );
  }

  return response.json();
}

// --- Lead Rating ---

type LeadRating = "Hot" | "Warm" | "Cold";

export function getLeadRating(score: number): LeadRating {
  if (score >= 80) return "Hot";
  if (score >= 60) return "Warm";
  return "Cold";
}

// --- Data Mapping ---

export function mapProspectToSalesforceLead(
  prospect: ProspectData,
  dataSource?: string,
): { payload: SalesforceLeadPayload; prospectId: number } {
  const { emails, phones } = resolveProspectContacts(prospect);

  const payload: SalesforceLeadPayload = {
    LastName: prospect.last_name,
    Company: prospect.company_name || "Unknown Company",
    LeadSource: "Audience AI",
    Status: "New",
  };

  if (prospect.first_name) payload.FirstName = prospect.first_name;
  if (prospect.title) payload.Title = prospect.title;
  if (emails[0]) payload.Email = emails[0];
  if (emails[1]) payload.Email_2__c = emails[1];
  if (emails[2]) payload.Email_3__c = emails[2];
  if (phones[0]) payload.Phone = phones[0];
  if (phones[1]) payload.Phone_2__c = phones[1];
  if (phones[2]) payload.Phone_3__c = phones[2];
  if (prospect.mobile_phone) payload.MobilePhone = prospect.mobile_phone;
  if (prospect.description) payload.Description = prospect.description;

  // Standard field - lead temperature rating
  payload.Rating = getLeadRating(prospect.best_segment_score);

  // Custom fields
  payload.Lead_Score__c = prospect.best_segment_score;
  if (prospect.category) payload.Category__c = prospect.category;
  if (prospect.persona) payload.Persona__c = prospect.persona;
  if (prospect.messaging_flow)
    payload.Messaging_Flow__c = JSON.stringify(prospect.messaging_flow);
  if (prospect.messaging_flow?.message_flow?.length)
    payload.Recommended_Approach__c = JSON.stringify(prospect.messaging_flow.message_flow);
  if (prospect.messaging_flow?.likely_objections?.length)
    payload.Likely_Objections__c = JSON.stringify(prospect.messaging_flow.likely_objections);

  // Data source tracking for authorization
  if (dataSource) payload.Audience_Data_Source__c = dataSource;

  return { payload, prospectId: prospect.id };
}

// --- Enrichment Payload Mapping ---

export function mapProspectToEnrichmentPayload(
  prospect: ProspectData,
  dataSource?: string,
): { payload: Partial<SalesforceLeadPayload>; prospectId: number } {
  const { emails, phones } = resolveProspectContacts(prospect);

  const payload: Partial<SalesforceLeadPayload> = {};

  // Always include lead score and rating (ICP core fields)
  payload.Lead_Score__c = prospect.best_segment_score;
  payload.Rating = getLeadRating(prospect.best_segment_score);

  // Conditionally add ICP custom fields
  if (prospect.category) payload.Category__c = prospect.category;
  if (prospect.persona) payload.Persona__c = prospect.persona;
  if (prospect.messaging_flow)
    payload.Messaging_Flow__c = JSON.stringify(prospect.messaging_flow);
  if (prospect.messaging_flow?.message_flow?.length)
    payload.Recommended_Approach__c = JSON.stringify(prospect.messaging_flow.message_flow);
  if (prospect.messaging_flow?.likely_objections?.length)
    payload.Likely_Objections__c = JSON.stringify(prospect.messaging_flow.likely_objections);

  // Add secondary contact fields only (indices 1 and 2)
  // Do NOT update primary email/phone to avoid overwriting user edits
  if (emails[1]) payload.Email_2__c = emails[1];
  if (emails[2]) payload.Email_3__c = emails[2];
  if (phones[1]) payload.Phone_2__c = phones[1];
  if (phones[2]) payload.Phone_3__c = phones[2];

  // Data source tracking for authorization
  if (dataSource) payload.Audience_Data_Source__c = dataSource;

  return { payload, prospectId: prospect.id };
}

// --- Custom Field Detection ---

export async function checkCustomFields(
  userId: string,
  tokens: SalesforceTokens,
): Promise<Set<string>> {
  const describe = await salesforceRequest<{
    fields: { name: string; updateable: boolean }[];
  }>(userId, tokens, "/sobjects/Lead/describe");

  const customFields = new Set<string>();
  for (const field of describe.fields) {
    if (field.name.endsWith("__c") && field.updateable) {
      customFields.add(field.name);
    }
  }
  return customFields;
}

export const CUSTOM_FIELD_KEYS: (keyof SalesforceLeadPayload)[] = [
  "Lead_Score__c",
  "Messaging_Flow__c",
  "Recommended_Approach__c",
  "Likely_Objections__c",
  "Category__c",
  "Persona__c",
  "Email_2__c",
  "Email_3__c",
  "Phone_2__c",
  "Phone_3__c",
  "Audience_Data_Source__c",
];

export function stripMissingCustomFields(
  payload: SalesforceLeadPayload,
  availableFields: Set<string>,
): { stripped: SalesforceLeadPayload; removedFields: string[] } {
  const stripped = { ...payload };
  const removedFields: string[] = [];

  for (const key of CUSTOM_FIELD_KEYS) {
    if (key in stripped && !availableFields.has(key)) {
      delete stripped[key];
      removedFields.push(key);
    }
  }

  return { stripped, removedFields };
}

// --- Batch Push ---

interface CompositeResult {
  id?: string;
  success: boolean;
  errors: { message: string; statusCode: string }[];
}

export async function pushLeadsBatch(
  userId: string,
  tokens: SalesforceTokens,
  leads: { payload: SalesforceLeadPayload; prospectId: number }[],
): Promise<SalesforceLeadResult[]> {
  const results: SalesforceLeadResult[] = [];
  const batchSize = 200;

  for (let i = 0; i < leads.length; i += batchSize) {
    const batch = leads.slice(i, i + batchSize);

    const compositeResults = await salesforceRequest<CompositeResult[]>(
      userId,
      tokens,
      "/composite/sobjects",
      {
        method: "POST",
        body: JSON.stringify({
          allOrNone: false,
          records: batch.map((lead) => ({
            attributes: { type: "Lead" },
            ...lead.payload,
          })),
        }),
      },
    );

    for (let j = 0; j < batch.length; j++) {
      const result = compositeResults[j];
      const isDuplicate = result.errors?.some(
        (e) => e.statusCode === "DUPLICATES_DETECTED",
      );
      results.push({
        prospectId: batch[j].prospectId,
        success: result.success,
        salesforceId: result.id,
        skipped: isDuplicate || undefined,
        error: result.errors?.length
          ? result.errors.map((e) => e.message).join("; ")
          : undefined,
      });
    }

    // Rate limiting: 500ms delay between batches
    if (i + batchSize < leads.length) {
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }

  return results;
}

// --- Batch Enrich ---

export async function enrichLeadsBatch(
  userId: string,
  tokens: SalesforceTokens,
  leads: { payload: Partial<SalesforceLeadPayload>; prospectId: number }[],
  duplicateMap: Map<number, string>,
): Promise<SalesforceLeadResult[]> {
  // Early return for empty leads
  if (leads.length === 0) {
    return [];
  }

  const results: SalesforceLeadResult[] = [];
  const batchSize = 200;

  for (let i = 0; i < leads.length; i += batchSize) {
    const batch = leads.slice(i, i + batchSize);

    const compositeResults = await _internal.salesforceRequest<CompositeResult[]>(
      userId,
      tokens,
      "/composite/sobjects",
      {
        method: "PATCH",
        body: JSON.stringify({
          allOrNone: false,
          records: batch.map((lead) => ({
            id: duplicateMap.get(lead.prospectId)!,
            attributes: { type: "Lead" },
            ...lead.payload,
          })),
        }),
      },
    );

    for (let j = 0; j < batch.length; j++) {
      const result = compositeResults[j];
      results.push({
        prospectId: batch[j].prospectId,
        success: result.success,
        // PATCH returns null for id on success in some SF versions; fall back to known ID
        salesforceId: result.id || duplicateMap.get(batch[j].prospectId),
        enriched: result.success || undefined,
        error: result.errors?.length
          ? result.errors.map((e) => e.message).join("; ")
          : undefined,
      });
    }

    // Rate limiting: 500ms delay between batches
    if (i + batchSize < leads.length) {
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }

  return results;
}

// --- Query Pushed Leads ---

interface SoqlQueryResponse {
  records: {
    Id: string;
    Email: string | null;
    Phone: string | null;
    FirstName: string | null;
    LastName: string | null;
    Company: string | null;
    CreatedDate: string;
  }[];
}

export async function queryPushedLeads(
  userId: string,
  tokens: SalesforceTokens,
  dataSource?: string,
): Promise<SalesforcePushedLead[]> {
  let soql = `SELECT Id, Email, Phone, FirstName, LastName, Company, CreatedDate FROM Lead WHERE LeadSource = 'Audience AI'`;

  // Filter by dataSource if provided
  if (dataSource) {
    const escapedDataSource = dataSource.replace(/'/g, "\\'");
    soql += ` AND Audience_Data_Source__c = '${escapedDataSource}'`;
  }

  soql += ` ORDER BY CreatedDate DESC`;

  const data = await salesforceRequest<SoqlQueryResponse>(
    userId,
    tokens,
    `/query?q=${encodeURIComponent(soql)}`,
  );

  return data.records.map((record) => ({
    salesforceId: record.Id,
    email: record.Email,
    phone: record.Phone,
    firstName: record.FirstName,
    lastName: record.LastName,
    company: record.Company,
    createdDate: record.CreatedDate,
  }));
}

// --- Duplicate Detection ---

interface DuplicateCheckLead {
  prospectId: number;
  email?: string;
  phone?: string;
}

export async function detectDuplicates(
  userId: string,
  tokens: SalesforceTokens,
  leads: DuplicateCheckLead[],
): Promise<Map<number, string>> {
  const duplicateMap = new Map<number, string>();

  // Early return for empty leads array
  if (leads.length === 0) {
    return duplicateMap;
  }

  // Step 1: Email matching (SOQL is case-insensitive natively)
  const leadsWithEmail = leads.filter((l) => l.email);
  if (leadsWithEmail.length > 0) {
    // Escape single quotes to prevent SOQL injection
    const escapedEmails = leadsWithEmail.map((l) =>
      l.email!.replace(/'/g, "\\'"),
    );
    const emailsInClause = escapedEmails.map((e) => `'${e}'`).join(",");
    const emailSOQL = `SELECT Id, Email FROM Lead WHERE Email IN (${emailsInClause})`;
    const emailResults = await _internal.salesforceRequest<{
      records: { Id: string; Email: string }[];
    }>(userId, tokens, `/query?q=${encodeURIComponent(emailSOQL)}`);

    const emailToSfId = new Map(
      emailResults.records.map((r) => [r.Email.toLowerCase(), r.Id]),
    );

    for (const lead of leadsWithEmail) {
      const sfId = emailToSfId.get(lead.email!.toLowerCase());
      if (sfId) duplicateMap.set(lead.prospectId, sfId);
    }
  }

  // Step 2: Phone fallback for leads not matched by email
  const unmatchedLeads = leads.filter(
    (l) => !duplicateMap.has(l.prospectId) && l.phone,
  );
  if (unmatchedLeads.length > 0) {
    const normalizedPhones = unmatchedLeads.map((l) =>
      normalizePhoneNumber(l.phone!),
    );
    const escapedPhones = normalizedPhones.map((p) => p.replace(/'/g, "\\'"));
    const phonesInClause = escapedPhones.map((p) => `'${p}'`).join(",");
    const phoneSOQL = `SELECT Id, Phone FROM Lead WHERE Phone IN (${phonesInClause})`;
    const phoneResults = await _internal.salesforceRequest<{
      records: { Id: string; Phone: string }[];
    }>(userId, tokens, `/query?q=${encodeURIComponent(phoneSOQL)}`);

    const phoneToSfId = new Map(
      phoneResults.records.map((r) => [r.Phone, r.Id]),
    );

    for (const lead of unmatchedLeads) {
      const normalized = normalizePhoneNumber(lead.phone!);
      const sfId = phoneToSfId.get(normalized);
      if (sfId) duplicateMap.set(lead.prospectId, sfId);
    }
  }

  return duplicateMap;
}

// --- Lead Ownership Verification ---

export async function verifyLeadOwnership(
  userId: string,
  tokens: SalesforceTokens,
  salesforceIds: string[],
  dataSource: string,
): Promise<Set<string>> {
  if (salesforceIds.length === 0) {
    return new Set();
  }

  // Escape single quotes to prevent SOQL injection
  const escapedDataSource = dataSource.replace(/'/g, "\\'");
  const escapedIds = salesforceIds.map((id) => id.replace(/'/g, "\\'"));
  const idsInClause = escapedIds.map((id) => `'${id}'`).join(",");

  const soql = `SELECT Id FROM Lead WHERE Id IN (${idsInClause}) AND Audience_Data_Source__c = '${escapedDataSource}'`;

  const data = await salesforceRequest<{ records: { Id: string }[] }>(
    userId,
    tokens,
    `/query?q=${encodeURIComponent(soql)}`,
  );

  return new Set(data.records.map((record) => record.Id));
}

// --- Batch Delete ---

interface CompositeDeleteResult {
  id: string;
  success: boolean;
  errors: { message: string; statusCode: string }[];
}

export async function deleteLeadsBatch(
  userId: string,
  tokens: SalesforceTokens,
  salesforceIds: string[],
): Promise<SalesforceDeleteResult[]> {
  const results: SalesforceDeleteResult[] = [];
  const batchSize = 200;

  for (let i = 0; i < salesforceIds.length; i += batchSize) {
    const batch = salesforceIds.slice(i, i + batchSize);
    const ids = batch.map(id => encodeURIComponent(id)).join(",");

    const compositeResults = await salesforceRequest<CompositeDeleteResult[]>(
      userId,
      tokens,
      `/composite/sobjects?ids=${ids}&allOrNone=false`,
      { method: "DELETE" },
    );

    for (let j = 0; j < batch.length; j++) {
      const result = compositeResults[j];
      results.push({
        salesforceId: batch[j],
        success: result.success,
        error: result.errors?.length
          ? result.errors.map((e) => e.message).join("; ")
          : undefined,
      });
    }

    // Rate limiting: 500ms delay between batches
    if (i + batchSize < salesforceIds.length) {
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }

  return results;
}

export function buildPushResponse(
  results: SalesforceLeadResult[],
  removedFields: string[],
): SalesforcePushResponse {
  const successful = results.filter((r) => r.success && !r.enriched).length;
  const enriched = results.filter((r) => r.enriched === true).length;
  const skipped = results.filter((r) => r.skipped).length;
  const failed = results.filter((r) => !r.success && !r.skipped && !r.enriched).length;

  const response: SalesforcePushResponse = {
    total: results.length,
    successful,
    enriched,
    failed,
    skipped,
    results,
  };

  if (removedFields.length > 0) {
    const fieldNames = removedFields
      .map((f) => f.replace("__c", ""))
      .join(", ");
    response.customFieldsWarning = `Custom fields not found in your Salesforce org: ${fieldNames}. Leads were created without these fields.`;
  }

  return response;
}

// --- Field-Level Security ---

const PERMISSION_SET_NAME = "AudienceAI";
const PERMISSION_SET_LABEL = "Audience AI";

/**
 * Grants FLS for all custom fields via a PermissionSet.
 * Profile-based FieldPermissions via API don't work on Standard Profiles
 * (System Administrator, etc.), so we use a PermissionSet assigned to the user instead.
 */
export async function grantFieldPermissions(
  userId: string,
  tokens: SalesforceTokens,
): Promise<void> {
  // 1. Get Salesforce user ID
  const userInfoResponse = await fetch(
    `${tokens.instance_url}/services/oauth2/userinfo`,
    { headers: { Authorization: `Bearer ${tokens.access_token}` } },
  );
  if (!userInfoResponse.ok) {
    console.warn("[FLS] Could not fetch userinfo — skipping");
    return;
  }
  const userInfo = await userInfoResponse.json() as { user_id?: string };
  const sfUserId = userInfo.user_id;
  if (!sfUserId) return;

  // 2. Find or create the PermissionSet
  const psQuery = await salesforceRequest<{ records: { Id: string }[] }>(
    userId, tokens,
    `/query?q=${encodeURIComponent(`SELECT Id FROM PermissionSet WHERE Name='${PERMISSION_SET_NAME}' LIMIT 1`)}`,
  );

  let permissionSetId: string;
  if (psQuery.records.length > 0) {
    permissionSetId = psQuery.records[0].Id;
  } else {
    const created = await salesforceRequest<{ id: string }>(
      userId, tokens,
      "/sobjects/PermissionSet/",
      {
        method: "POST",
        body: JSON.stringify({ Name: PERMISSION_SET_NAME, Label: PERMISSION_SET_LABEL }),
      },
    );
    permissionSetId = created.id;
  }

  // 3. Grant read + edit FieldPermissions on the PermissionSet for each custom field
  for (const fieldApiName of CUSTOM_FIELD_KEYS) {
    // Check if permission already exists
    const existing = await salesforceRequest<{ records: { Id: string }[] }>(
      userId, tokens,
      `/query?q=${encodeURIComponent(`SELECT Id FROM FieldPermissions WHERE ParentId='${permissionSetId}' AND Field='Lead.${fieldApiName}' LIMIT 1`)}`,
    );
    if (existing.records.length > 0) continue;

    try {
      await salesforceRequest(userId, tokens, "/sobjects/FieldPermissions/", {
        method: "POST",
        body: JSON.stringify({
          SobjectType: "Lead",
          Field: `Lead.${fieldApiName}`,
          ParentId: permissionSetId,
          PermissionsEdit: true,
          PermissionsRead: true,
        }),
      });
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      console.warn(`[FLS] Could not grant permission for ${fieldApiName}:`, msg);
    }
  }

  // 4. Assign PermissionSet to the current user if not already assigned
  const assignQuery = await salesforceRequest<{ records: { Id: string }[] }>(
    userId, tokens,
    `/query?q=${encodeURIComponent(`SELECT Id FROM PermissionSetAssignment WHERE PermissionSetId='${permissionSetId}' AND AssigneeId='${sfUserId}' LIMIT 1`)}`,
  );
  if (assignQuery.records.length === 0) {
    await salesforceRequest(userId, tokens, "/sobjects/PermissionSetAssignment/", {
      method: "POST",
      body: JSON.stringify({ PermissionSetId: permissionSetId, AssigneeId: sfUserId }),
    });
  }
}

// --- Custom Field Creation ---

interface FieldSpec {
  apiName: string;
  label: string;
  description: string;
  metadata: {
    type: "Number" | "Text" | "LongTextArea";
    precision?: number;
    scale?: number;
    length?: number;
    visibleLines?: number;
  };
}

const FIELD_SPECS: FieldSpec[] = [
  {
    apiName: "Lead_Score__c",
    label: "Lead Score",
    description: "ICP lead score (0-100) indicating prospect quality and fit",
    metadata: { type: "Number", precision: 3, scale: 0 },
  },
  {
    apiName: "Category__c",
    label: "Category",
    description: "ICP category classification for this lead",
    metadata: { type: "Text", length: 255 },
  },
  {
    apiName: "Persona__c",
    label: "Persona",
    description: "ICP persona type for this lead",
    metadata: { type: "Text", length: 255 },
  },
  {
    apiName: "Messaging_Flow__c",
    label: "Messaging Flow",
    description: "Recommended messaging sequence for engaging this lead persona",
    metadata: { type: "LongTextArea", length: 32768, visibleLines: 5 },
  },
  {
    apiName: "Recommended_Approach__c",
    label: "Recommended Approach",
    description: "Suggested sales approach strategy for this lead",
    metadata: { type: "LongTextArea", length: 32768, visibleLines: 5 },
  },
  {
    apiName: "Likely_Objections__c",
    label: "Likely Objections",
    description: "Common objections this lead persona may raise",
    metadata: { type: "LongTextArea", length: 32768, visibleLines: 5 },
  },
  {
    apiName: "Email_2__c",
    label: "Email 2",
    description: "Secondary email address for the lead",
    metadata: { type: "Text", length: 80 },
  },
  {
    apiName: "Email_3__c",
    label: "Email 3",
    description: "Tertiary email address for the lead",
    metadata: { type: "Text", length: 80 },
  },
  {
    apiName: "Phone_2__c",
    label: "Phone 2",
    description: "Secondary phone number for the lead",
    metadata: { type: "Text", length: 40 },
  },
  {
    apiName: "Phone_3__c",
    label: "Phone 3",
    description: "Tertiary phone number for the lead",
    metadata: { type: "Text", length: 40 },
  },
  {
    apiName: "Audience_Data_Source__c",
    label: "Audience Data Source",
    description: "Identifies which Audience data source pushed this lead",
    metadata: { type: "Text", length: 255 },
  },
];

/**
 * Formats field metadata into a human-readable type specification string.
 * Used for generating manual field creation instructions.
 */
function formatFieldTypeInfo(spec: FieldSpec): string {
  switch (spec.metadata.type) {
    case "Number":
      return `Number(${spec.metadata.precision}, ${spec.metadata.scale})`;
    case "Text":
      return `Text(${spec.metadata.length})`;
    case "LongTextArea":
      return `LongTextArea(${spec.metadata.length})`;
  }
}

// Export internal dependencies for testing
export const _internal = {
  checkCustomFields,
  salesforceRequest,
  FIELD_SPECS,
  formatFieldTypeInfo,
  detectDuplicates,
  enrichLeadsBatch,
};

/**
 * Creates custom fields on the Salesforce Lead object via the Tooling API.
 *
 * This function creates 6 custom fields to store ICP intelligence data (lead score,
 * category, persona, messaging flow, recommended approach, and likely objections).
 *
 * @param userId - The user ID for token retrieval
 * @param tokens - Salesforce OAuth tokens
 * @returns Promise resolving to field creation results with counts and per-field status
 * @throws Error with "Customize Application" message if user lacks permission to create fields
 *
 * Behavior:
 * - Detects existing fields before attempting creation (skips with "existed" status)
 * - Creates fields via POST to /tooling/sobjects/CustomField/
 * - On INSUFFICIENT_ACCESS error, throws with manual field creation instructions
 * - On individual field failures, continues creating remaining fields (graceful degradation)
 * - Returns accurate counts of created, existed, and failed fields
 */
export async function createCustomFields(
  userId: string,
  tokens: SalesforceTokens,
): Promise<FieldCreationResponse> {
  // Step 1: Check which fields already exist
  const existingFields = await _internal.checkCustomFields(userId, tokens);

  // Initialize results tracking
  const results: FieldCreationResult[] = [];
  let created = 0;
  let existed = 0;
  let failed = 0;

  // Step 2: Process each field
  for (const spec of _internal.FIELD_SPECS) {
    // Skip if field already exists
    if (existingFields.has(spec.apiName)) {
      results.push({
        field: spec.apiName,
        status: "existed",
      });
      existed++;
      continue;
    }

    // Attempt to create the field
    try {
      await _internal.salesforceRequest(
        userId,
        tokens,
        "/tooling/sobjects/CustomField/",
        {
          method: "POST",
          body: JSON.stringify({
            FullName: `Lead.${spec.apiName}`,
            Metadata: {
              label: spec.label,
              description: spec.description,
              required: false,
              ...spec.metadata,
            },
          }),
        },
      );

      results.push({
        field: spec.apiName,
        status: "created",
      });
      created++;
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : String(error);

      // Check for permission error
      if (errorMessage.includes("INSUFFICIENT_ACCESS")) {
        // Build detailed error message with manual instructions
        const fieldInstructions = _internal.FIELD_SPECS.map(f =>
          `  - ${f.apiName} (${f.label}): ${_internal.formatFieldTypeInfo(f)}`
        ).join("\n");

        throw new Error(
          `Permission denied: Your Salesforce user lacks the "Customize Application" permission required to create custom fields.\n\n` +
          `Please contact your Salesforce administrator to either:\n` +
          `1. Grant you the "Customize Application" permission, or\n` +
          `2. Manually create these fields on the Lead object:\n\n` +
          fieldInstructions
        );
      }

      // Field already exists in Salesforce — treat as "existed", not failure
      if (errorMessage.includes("DUPLICATE_DEVELOPER_NAME")) {
        results.push({ field: spec.apiName, status: "existed" });
        existed++;
        continue;
      }

      // For other errors, mark field as failed and continue
      results.push({
        field: spec.apiName,
        status: "failed",
        error: errorMessage,
      });
      failed++;
    }
  }

  // Step 3: Grant FLS so fields appear as updateable in describe for this user's profile.
  // Fields created via Tooling API are not automatically visible — FLS must be set explicitly.
  try {
    await grantFieldPermissions(userId, tokens);
  } catch (error) {
    console.warn("[createCustomFields] FLS grant failed (non-fatal):", error);
  }

  // Step 4: Return summary
  return {
    total: _internal.FIELD_SPECS.length,
    created,
    existed,
    failed,
    results,
  };
}
