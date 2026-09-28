import type {
  ChatRequest,
  ChatResponse,
  ChatSessionDetailResponse,
  ChatSessionsResponse,
  OnboardingChatResponse,
} from "@/types/ai-chat";
import type {
  AudienceData,
  CategoriesResponse,
  CategoryMetadata,
  ICPData,
  LeadData,
  PersonasResponse,
  PipelineJob,
  PipelineJobType,
  ProspectData,
  RevenueTrendsResponse,
  StartPipelineResponse,
} from "@/types/api";

const API_BASE = "/api/proxy";
const DEFAULT_TIMEOUT = 60000;

export class APIError extends Error {
  constructor(
    message: string,
    public status: number,
    public isNetworkError: boolean = false,
  ) {
    super(message);
    this.name = "APIError";
  }

  get isAuthError(): boolean {
    return this.status === 401 || this.status === 403;
  }
}

export function isAuthError(error: unknown): boolean {
  return error instanceof APIError && error.isAuthError;
}

export function handleAuthError(error: unknown): void {
  if (isAuthError(error) && typeof window !== "undefined") {
    const apiError = error as APIError;
    if (apiError.status === 403) {
      window.location.href = "/unauthorized?reason=no_data_source";
    } else {
      window.location.href = "/";
    }
  }
}

interface FetchOptions {
  timeout?: number;
}

async function fetchAPI<T>(
  endpoint: string,
  options: FetchOptions = {},
): Promise<T> {
  const { timeout = DEFAULT_TIMEOUT } = options;

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeout);

    const response = await fetch(`${API_BASE}${endpoint}`, {
      signal: controller.signal,
      credentials: "include",
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `API request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }

    if (error instanceof TypeError) {
      throw new APIError("Network error: Unable to reach the server", 0, true);
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new APIError(
        "Request timeout: Server took too long to respond",
        408,
      );
    }

    throw new APIError("An unexpected error occurred", 500);
  }
}

function buildEndpointUrl(
  path: string,
  params: Record<string, string | number | undefined>,
): string {
  const searchParams = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined) {
      searchParams.append(key, String(value));
    }
  });

  // URLSearchParams encodes spaces as '+' (form encoding),
  // but the API expects '%20' (URL encoding)
  const queryString = searchParams.toString().replace(/\+/g, "%20");
  return queryString ? `${path}?${queryString}` : path;
}

export async function getCategories(): Promise<CategoriesResponse> {
  return fetchAPI<CategoriesResponse>("/api/categories");
}

export async function getAudienceData(
  category?: string,
): Promise<AudienceData[]> {
  const endpoint = buildEndpointUrl("/api/audience", {
    category: category || "all",
  });
  return fetchAPI<AudienceData[]>(endpoint);
}

export async function getCategoryMetadata(): Promise<CategoryMetadata[]> {
  return fetchAPI<CategoryMetadata[]>("/api/icp");
}

export async function getICPData(
  category: string,
  personaName?: string,
): Promise<ICPData> {
  if (!category) {
    throw new APIError("Category is required", 400);
  }

  const endpoint = buildEndpointUrl("/api/icp", {
    category,
    persona_name: personaName,
  });
  return fetchAPI<ICPData>(endpoint);
}

// Extracts keyword from persona name for API query
// e.g., "Fashion-Forward Urban Professional" → "fashion"
export function getPersonaKeyword(personaName: string): string {
  const firstWord = personaName.split(/[\s-]/)[0];
  return firstWord.toLowerCase();
}

export async function getLeadsData(
  category: string,
  limit: number = 50,
): Promise<LeadData[]> {
  if (!category) {
    throw new APIError("Category is required", 400);
  }

  const endpoint = buildEndpointUrl("/api/leads", { category, limit });
  return fetchAPI<LeadData[]>(endpoint);
}

export async function getPersonasData(segment: string): Promise<PersonasResponse> {
  if (!segment) {
    throw new APIError("Segment is required", 400);
  }

  const endpoint = buildEndpointUrl("/api/personas", { segment });
  return fetchAPI<PersonasResponse>(endpoint);
}

// URL slug to category name mapping
export const CATEGORY_SLUG_MAP: Record<string, string> = {
  "season-tickets": "Season Ticket",
  "suite-leases": "Suite Lease",
  "suite-rentals": "Suite Rental",
  "corporate-sponsorships": "Corporate Sponsor",
  unknown: "Unknown",
} as const;

// Reverse mapping: category name to URL slug
export const CATEGORY_TO_SLUG_MAP: Record<string, string> = {
  "Season Ticket": "season-tickets",
  "Suite Lease": "suite-leases",
  "Suite Rental": "suite-rentals",
  "Corporate Sponsor": "corporate-sponsorships",
  Unknown: "unknown",
} as const;

export function getCategoryFromSlug(slug: string): string {
  const decoded = decodeURIComponent(slug);
  if (CATEGORY_SLUG_MAP[decoded]) {
    return CATEGORY_SLUG_MAP[decoded];
  }
  // Convert slug back to category: "kids-club" → "Kids Club"
  return decoded
    .split("-")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function getSlugFromCategory(category: string): string {
  if (!category) return "";
  return (
    CATEGORY_TO_SLUG_MAP[category] || category.toLowerCase().replace(/ /g, "-")
  );
}

export type TrendsGranularity = "daily" | "weekly" | "monthly";

export async function getRevenueTrends(params: {
  category?: string;
  startDate?: string;
  endDate?: string;
  granularity?: TrendsGranularity;
  persona?: string;
}): Promise<RevenueTrendsResponse> {
  const endpoint = buildEndpointUrl("/api/trends/revenue", {
    category: params.category,
    start_date: params.startDate,
    end_date: params.endDate,
    granularity: params.granularity,
    persona: params.persona,
  });
  return fetchAPI<RevenueTrendsResponse>(endpoint);
}

export interface ProspectFilters {
  zip?: string;
  cbsa?: number;
  city?: string;
  state?: string;
  county?: string;
}

export async function getProspectsData(filters?: ProspectFilters): Promise<ProspectData[]> {
  const endpoint = buildEndpointUrl("/api/prospects", {
    limit: 1000000,
    zip: filters?.zip,
    cbsa: filters?.cbsa,
    city: filters?.city,
    state: filters?.state,
    county: filters?.county,
  });
  return fetchAPI<ProspectData[]>(endpoint);
}

export async function updateProspects(
  prospectIds: number[],
  data: { is_contacted?: boolean; is_deleted?: boolean }
): Promise<ProspectData[]> {
  const endpoint = `/api/prospects`;

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT);

    const response = await fetch(`${API_BASE}${endpoint}`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ prospect_ids: prospectIds, ...data }),
      signal: controller.signal,
      credentials: "include",
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `API request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }

    if (error instanceof TypeError) {
      throw new APIError("Network error: Unable to reach the server", 0, true);
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new APIError(
        "Request timeout: Server took too long to respond",
        408,
      );
    }

    throw new APIError("An unexpected error occurred", 500);
  }
}

// 15 min — matches the route's maxDuration=800 for synchronous backend calls.
const SOURCE_LEADS_TIMEOUT = 15 * 60 * 1000;

export async function startSourceLeads(
  category: string,
  personaName: string,
  limit: number = 100,
): Promise<StartPipelineResponse> {
  const endpoint = "/api/leads/source/start";

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), SOURCE_LEADS_TIMEOUT);

    const response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ category, personaName, limit }),
      signal: controller.signal,
      credentials: "include",
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `API request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }

    if (error instanceof TypeError) {
      throw new APIError("Network error: Unable to reach the server", 0, true);
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new APIError(
        "Request timeout: Server took too long to respond",
        408,
      );
    }

    throw new APIError("An unexpected error occurred", 500);
  }
}

export async function getSourceLeadsStatus(
  jobId: string,
): Promise<PipelineJob> {
  const endpoint = `/api/leads/source/status/${encodeURIComponent(jobId)}`;

  try {
    const response = await fetch(endpoint, {
      credentials: "include",
    });

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `API request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }
    if (error instanceof TypeError) {
      throw new APIError("Network error: Unable to reach the server", 0, true);
    }
    throw new APIError("An unexpected error occurred", 500);
  }
}

export async function fetchChatSession(
  sessionId: string,
): Promise<ChatSessionDetailResponse> {
  const endpoint = `/api/chat/sessions/${sessionId}`;

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT);

    const response = await fetch(endpoint, {
      signal: controller.signal,
      credentials: "include",
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `API request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }

    if (error instanceof TypeError) {
      throw new APIError("Network error: Unable to reach the server", 0, true);
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new APIError(
        "Request timeout: Server took too long to respond",
        408,
      );
    }

    throw new APIError("An unexpected error occurred", 500);
  }
}

export async function sendChatMessage(
  data: ChatRequest,
): Promise<ChatResponse> {
  const endpoint = "/api/chat";

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT);

    const response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
      signal: controller.signal,
      credentials: "include",
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `API request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }

    if (error instanceof TypeError) {
      throw new APIError("Network error: Unable to reach the server", 0, true);
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new APIError(
        "Request timeout: Server took too long to respond",
        408,
      );
    }

    throw new APIError("An unexpected error occurred", 500);
  }
}

export async function sendOnboardingMessage(
  data: ChatRequest,
): Promise<OnboardingChatResponse> {
  const endpoint = "/api/onboarding-chat";
  const ONBOARDING_TIMEOUT = 120_000;

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), ONBOARDING_TIMEOUT);

    const response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
      signal: controller.signal,
      credentials: "include",
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `API request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }

    if (error instanceof TypeError) {
      throw new APIError("Network error: Unable to reach the server", 0, true);
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new APIError(
        "Request timeout: Server took too long to respond",
        408,
      );
    }

    throw new APIError("An unexpected error occurred", 500);
  }
}

export async function fetchChatSessions(): Promise<ChatSessionsResponse> {
  const endpoint = "/api/chat/sessions";

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT);
    const response = await fetch(endpoint, {
      signal: controller.signal,
      credentials: "include",
    });
    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      throw new APIError(
        errorBody.message || errorBody.error || `API request failed: ${response.statusText}`,
        response.status,
      );
    }
    return response.json();
  } catch (error) {
    if (error instanceof APIError) throw error;
    if (error instanceof TypeError)
      throw new APIError("Network error: Unable to reach the server", 0, true);
    if (error instanceof DOMException && error.name === "AbortError")
      throw new APIError("Request timeout: Server took too long to respond", 408);
    throw new APIError("An unexpected error occurred", 500);
  }
}

export async function deleteChatSession(sessionId: string): Promise<void> {
  const endpoint = `/api/chat/sessions/${sessionId}`;

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT);
    const response = await fetch(endpoint, {
      method: "DELETE",
      signal: controller.signal,
      credentials: "include",
    });
    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      throw new APIError(
        errorBody.message || errorBody.error || `API request failed: ${response.statusText}`,
        response.status,
      );
    }
  } catch (error) {
    if (error instanceof APIError) throw error;
    if (error instanceof TypeError)
      throw new APIError("Network error: Unable to reach the server", 0, true);
    if (error instanceof DOMException && error.name === "AbortError")
      throw new APIError("Request timeout: Server took too long to respond", 408);
    throw new APIError("An unexpected error occurred", 500);
  }
}

export async function getPipelineJobStatus(
  type: PipelineJobType,
  jobId: string,
): Promise<PipelineJob> {
  const baseMap: Record<PipelineJobType, string> = {
    audiences: "/api/pipeline",
    "lead-scoring": "/api/lead-scoring",
    "source-leads": "/api/leads/source",
  };
  const endpoint = `${baseMap[type]}/status/${encodeURIComponent(jobId)}`;

  try {
    const response = await fetch(endpoint, {
      credentials: "include",
    });

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      const errorMessage =
        errorBody.message ||
        errorBody.error ||
        `API request failed: ${response.statusText}`;

      throw new APIError(errorMessage, response.status);
    }

    return response.json();
  } catch (error) {
    if (error instanceof APIError) {
      throw error;
    }

    throw new APIError("Failed to fetch pipeline status", 500);
  }
}
