export interface SalesforceTokens {
  access_token: string;
  refresh_token: string;
  instance_url: string;
  issued_at: string;
}

export interface SalesforceConnectionStatus {
  connected: boolean;
  instanceUrl?: string;
  connectedAt?: string;
  fieldSetup?: SalesforceFieldStatus | null;
}

export interface SalesforceLeadPayload {
  LastName: string;
  FirstName?: string;
  Title?: string;
  Company: string;
  Email?: string;
  Phone?: string;
  MobilePhone?: string;
  Description?: string;
  LeadSource: string;
  Status: string;
  Rating?: "Hot" | "Warm" | "Cold";
  // Custom fields (optional - may not exist in user's org)
  Lead_Score__c?: number;
  Messaging_Flow__c?: string;
  Recommended_Approach__c?: string;
  Likely_Objections__c?: string;
  Category__c?: string;
  Persona__c?: string;
  // Phase 6: Secondary contact fields
  Email_2__c?: string;
  Email_3__c?: string;
  Phone_2__c?: string;
  Phone_3__c?: string;
  // Authorization: Data source tracking
  Audience_Data_Source__c?: string;
}

export interface SalesforceLeadResult {
  prospectId: number;
  success: boolean;
  salesforceId?: string;
  error?: string;
  skipped?: boolean;
  enriched?: boolean;
}

export interface SalesforcePushResponse {
  total: number;
  successful: number;
  enriched: number;
  failed: number;
  skipped: number;
  results: SalesforceLeadResult[];
  customFieldsWarning?: string;
}

export interface SalesforcePushedLead {
  salesforceId: string;
  email: string | null;
  phone: string | null;
  firstName: string | null;
  lastName: string | null;
  company: string | null;
  createdDate: string; // ISO 8601
}

export interface SalesforceDeleteResult {
  salesforceId: string;
  success: boolean;
  error?: string;
}

export interface SalesforceDeleteResponse {
  total: number;
  successful: number;
  failed: number;
  results: SalesforceDeleteResult[];
}

export interface SalesforceSettings {
  autoPush: boolean;
}

export interface SalesforceSyncEntry {
  salesforceId: string;
  syncDate: string;
}

// --- Custom Field Creation ---

export interface FieldCreationResult {
  field: string;              // Field API name (e.g., "Lead_Score__c")
  status: "created" | "existed" | "failed";
  error?: string;             // Only present if status is "failed"
}

export interface FieldCreationResponse {
  total: number;              // Total fields attempted (always 6)
  created: number;            // Successfully created count
  existed: number;            // Already existed (skipped) count
  failed: number;             // Failed to create count
  results: FieldCreationResult[];  // Per-field details
  permissionError?: boolean;  // True if INSUFFICIENT_ACCESS encountered
  fallbackInstructions?: string;  // Manual field creation instructions (ERRH-04)
}

export interface SalesforceFieldStatus {
  status: "pending" | "completed" | "partial" | "failed";
  createdAt: string;          // ISO 8601 timestamp
  total?: number;             // Total fields attempted
  created?: number;           // Successfully created count
  existed?: number;           // Already existed count
  failed?: number;            // Failed to create count
  results?: FieldCreationResult[];  // Per-field details
  error?: string;             // Only present if status is "failed"
  fieldReady?: boolean;       // true once describe confirms all custom fields propagated
  fieldReadyAt?: string;      // ISO 8601 — when propagation was confirmed
  propagationTimedOut?: boolean; // true if 35-min timeout reached without confirmation
}

// --- Push History ---

export interface SalesforcePushHistoryRecord {
  id: string;             // UUID for deduplication
  timestamp: string;      // ISO 8601 — when push completed
  trigger: "Auto-push" | "Manual";
  total: number;
  successful: number;
  enriched: number;
  failed: number;
  skipped: number;
}
