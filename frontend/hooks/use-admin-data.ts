"use client";

import type { DataSourceItem, DataSourcesResponse } from "@/app/api/admin/data-sources/route";
import type {
  DomainMappingItem,
  DomainMappingsResponse,
} from "@/app/api/admin/domain-mappings/route";
import type { AdminUsersResponse } from "@/app/api/admin/users/route";
import type { DataSource, FeatureKey } from "@/types/globals";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

const QUERY_KEYS = {
  adminUsers: (query: string) => ["admin", "users", query] as const,
  dataSources: ["admin", "data-sources"] as const,
  domainMappings: ["admin", "domain-mappings"] as const,
};

async function fetchAdminUsers(query: string): Promise<AdminUsersResponse> {
  const params = new URLSearchParams();
  if (query) params.set("query", query);
  params.set("limit", "100");

  const response = await fetch(`/api/admin/users?${params.toString()}`);
  if (!response.ok) {
    throw new Error("Failed to fetch users");
  }
  return response.json();
}

async function fetchDataSources(): Promise<DataSourcesResponse> {
  const response = await fetch("/api/admin/data-sources");
  if (!response.ok) {
    throw new Error("Failed to fetch data sources");
  }
  return response.json();
}

async function updateUser(
  userId: string,
  data: { dataSource: DataSource | null; featureAccess?: Partial<Record<FeatureKey, boolean>> }
): Promise<{ success: boolean; dataSource: DataSource | null }> {
  const response = await fetch(`/api/admin/users/${userId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || "Failed to update user");
  }
  return response.json();
}

export function useAdminUsers(query: string = "") {
  return useQuery({
    queryKey: QUERY_KEYS.adminUsers(query),
    queryFn: () => fetchAdminUsers(query),
  });
}

export function useDataSources() {
  return useQuery({
    queryKey: QUERY_KEYS.dataSources,
    queryFn: fetchDataSources,
    staleTime: 5 * 60 * 1000,
  });
}

export function useUpdateUser() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      userId,
      dataSource,
      featureAccess,
    }: {
      userId: string;
      dataSource: DataSource | null;
      featureAccess?: Partial<Record<FeatureKey, boolean>>;
    }) => updateUser(userId, { dataSource, featureAccess }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
  });
}

export interface CreateDataSourcePayload {
  name: string;
  display_name?: string;
  description?: string;
}

async function createDataSource(
  data: CreateDataSourcePayload
): Promise<DataSourceItem> {
  const response = await fetch("/api/admin/data-sources", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || "Failed to create data source");
  }
  return response.json();
}

async function updateDataSource(
  id: number,
  data: { display_name?: string; description?: string }
): Promise<DataSourceItem> {
  const response = await fetch(`/api/admin/data-sources/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || "Failed to update data source");
  }
  return response.json();
}

async function deleteDataSource(id: number): Promise<void> {
  const response = await fetch(`/api/admin/data-sources/${id}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || "Failed to delete data source");
  }
}

export function useCreateDataSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CreateDataSourcePayload) => createDataSource(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.dataSources });
    },
  });
}

export function useUpdateDataSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      data,
    }: {
      id: number;
      data: { display_name?: string; description?: string };
    }) => updateDataSource(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.dataSources });
    },
  });
}

export function useDeleteDataSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: number) => deleteDataSource(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.dataSources });
    },
  });
}

// --- Domain Mappings ---

async function fetchDomainMappings(): Promise<DomainMappingsResponse> {
  const response = await fetch("/api/admin/domain-mappings");
  if (!response.ok) {
    throw new Error("Failed to fetch domain mappings");
  }
  return response.json();
}

export interface CreateDomainMappingPayload {
  domain: string;
  data_source_name: string;
  default_feature_access?: Record<string, boolean>;
}

async function createDomainMapping(
  data: CreateDomainMappingPayload
): Promise<DomainMappingItem> {
  const response = await fetch("/api/admin/domain-mappings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || "Failed to create domain mapping");
  }
  return response.json();
}

async function updateDomainMapping(
  id: number,
  data: { data_source_name?: string; default_feature_access?: Record<string, boolean> | null }
): Promise<DomainMappingItem> {
  const response = await fetch(`/api/admin/domain-mappings/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || "Failed to update domain mapping");
  }
  return response.json();
}

async function deleteDomainMapping(id: number): Promise<void> {
  const response = await fetch(`/api/admin/domain-mappings/${id}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || "Failed to delete domain mapping");
  }
}

export function useDomainMappings() {
  return useQuery({
    queryKey: QUERY_KEYS.domainMappings,
    queryFn: fetchDomainMappings,
    staleTime: 5 * 60 * 1000,
  });
}

export function useCreateDomainMapping() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CreateDomainMappingPayload) => createDomainMapping(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.domainMappings });
    },
  });
}

export function useUpdateDomainMapping() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      data,
    }: {
      id: number;
      data: { data_source_name?: string; default_feature_access?: Record<string, boolean> | null };
    }) => updateDomainMapping(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.domainMappings });
    },
  });
}

export function useDeleteDomainMapping() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: number) => deleteDomainMapping(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.domainMappings });
    },
  });
}
