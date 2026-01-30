"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

export interface GeoSettings {
  geo_state: string | null;
  geo_city: string | null;
  geo_zip: string | null;
  geo_radius_miles: number | null;
}

const GEO_SETTINGS_KEY = ["geo-settings"] as const;

export function useGeoSettings() {
  return useQuery<GeoSettings>({
    queryKey: GEO_SETTINGS_KEY,
    queryFn: async () => {
      const response = await fetch("/api/geo-settings", {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to fetch geo settings");
      return response.json();
    },
    staleTime: 60 * 1000,
  });
}

export function useUpdateGeoSettings() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (params: {
      geo_state?: string;
      geo_city?: string;
      geo_zip?: string;
      geo_radius_miles: number;
    }) => {
      const response = await fetch("/api/geo-settings", {
        method: "PUT",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(params),
      });
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || "Failed to update geo settings");
      }
      return response.json();
    },
    onSuccess: (data) => {
      if (data && typeof data === "object") {
        queryClient.setQueryData(GEO_SETTINGS_KEY, {
          geo_state: data.geo_state ?? null,
          geo_city: data.geo_city ?? null,
          geo_zip: data.geo_zip ?? null,
          geo_radius_miles: data.geo_radius_miles ?? null,
        });
      }
    },
  });
}

export function useClearGeoSettings() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      const response = await fetch("/api/geo-settings", {
        method: "DELETE",
        credentials: "include",
      });
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || "Failed to clear geo settings");
      }
      return response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: GEO_SETTINGS_KEY });
    },
  });
}
