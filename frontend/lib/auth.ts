import { backendFetch } from "@/lib/jwt";
import type { DataSource, FeatureKey } from "@/types/globals";
import { auth } from "@clerk/nextjs/server";

export class UnauthorizedError extends Error {
  constructor(message: string = "Unauthorized") {
    super(message);
    this.name = "UnauthorizedError";
  }
}

export class NoDataSourceError extends Error {
  constructor(message: string = "No data source assigned to user") {
    super(message);
    this.name = "NoDataSourceError";
  }
}

export class ForbiddenError extends Error {
  constructor(message: string = "Forbidden") {
    super(message);
    this.name = "ForbiddenError";
  }
}

// --- Domain mapping cache (in-memory with TTL) ---

interface DomainMappingEntry {
  data_source_name: string;
  default_feature_access: Record<string, boolean> | null;
}

interface DomainMappingsCache {
  mappings: Map<string, DomainMappingEntry>;
  expiresAt: number;
}

let domainMappingsCache: DomainMappingsCache | null = null;
const DOMAIN_CACHE_TTL_MS = 5 * 60 * 1000; // 5 minutes

async function loadDomainMappings(): Promise<Map<string, DomainMappingEntry>> {
  if (domainMappingsCache && Date.now() < domainMappingsCache.expiresAt) {
    return domainMappingsCache.mappings;
  }

  try {
    const response = await backendFetch(
      `${process.env.EXTERNAL_API_BASE_URL}/api/admin/domain-mappings`
    );

    if (!response.ok) {
      throw new Error(`Failed to fetch domain mappings: ${response.status}`);
    }

    const data: Array<{
      domain: string;
      data_source_name: string;
      default_feature_access: Record<string, boolean> | null;
    }> = await response.json();

    const mappings = new Map<string, DomainMappingEntry>();
    for (const entry of data) {
      mappings.set(entry.domain.toLowerCase(), {
        data_source_name: entry.data_source_name,
        default_feature_access: entry.default_feature_access,
      });
    }

    domainMappingsCache = { mappings, expiresAt: Date.now() + DOMAIN_CACHE_TTL_MS };
    return mappings;
  } catch (error) {
    console.error("Failed to load domain mappings from backend:", error);
    // Return cached data if available (even if expired), otherwise empty
    return domainMappingsCache?.mappings ?? new Map();
  }
}

export async function getDomainMapping(
  email: string
): Promise<DomainMappingEntry | null> {
  const domain = email.split("@")[1]?.toLowerCase();
  if (!domain) return null;

  const mappings = await loadDomainMappings();
  return mappings.get(domain) ?? null;
}

export async function getDataSourceForEmail(
  email: string
): Promise<DataSource | null> {
  const mapping = await getDomainMapping(email);
  return mapping ? (mapping.data_source_name as DataSource) : null;
}

export function isValidDataSource(value: unknown): value is DataSource {
  return typeof value === "string" && value.trim().length > 0;
}

export async function getUserDataSource(): Promise<DataSource> {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    throw new UnauthorizedError();
  }

  const dataSource = sessionClaims?.metadata?.dataSource;

  if (!dataSource || !isValidDataSource(dataSource)) {
    throw new NoDataSourceError();
  }

  return dataSource;
}

export async function getUserDataSourceOrNull(): Promise<DataSource | null> {
  try {
    return await getUserDataSource();
  } catch {
    return null;
  }
}

export async function isAdmin(): Promise<boolean> {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return false;
  }

  return sessionClaims?.metadata?.admin === true;
}

export async function requireAdmin(): Promise<void> {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    throw new UnauthorizedError();
  }

  if (sessionClaims?.metadata?.admin !== true) {
    throw new ForbiddenError("Admin access required");
  }
}

export async function hasFeatureAccess(feature: FeatureKey): Promise<boolean> {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return false;
  }

  if (sessionClaims?.metadata?.admin === true) {
    return true;
  }

  return sessionClaims?.metadata?.featureAccess?.[feature] === true;
}

export async function requireFeatureAccess(feature: FeatureKey): Promise<void> {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    throw new UnauthorizedError();
  }

  if (sessionClaims?.metadata?.admin === true) {
    return;
  }

  if (sessionClaims?.metadata?.featureAccess?.[feature] !== true) {
    throw new ForbiddenError(`Access to ${feature} is required`);
  }
}
