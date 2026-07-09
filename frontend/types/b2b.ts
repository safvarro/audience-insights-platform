import type { KeyTrait, StadiumDistanceData } from "@/types/api";

export interface B2BFirmographics {
  top_industries: Array<{ name: string; percentage: number }>;
  distance_from_stadium: Record<string, StadiumDistanceData>;
  hiring_signals: Array<{
    department: string;
    open_positions: number;
    trend: "up" | "down" | "stable";
  }>;
  digital_signals: {
    web_traffic: { value: string; trend: "up" | "down" | "stable" };
    ad_spend: Array<{ bucket: string; percentage: number }>;
    linkedin_followers: { value: string; trend: "up" | "down" | "stable" };
  };
  company_size: Array<{ band: string; percentage: number }>;
  revenue_range: Array<{ band: string; percentage: number }>;
  growth_state: { actively_hiring_pct: number; growth_era_pct: number };
  geo_split: { local_pct: number; regional_pct: number; national_pct: number };
  role_clusters: Array<{ role: string; percentage: number }>;
}

export interface B2BTraits {
  business_traits: KeyTrait[];
  decision_maker_traits: KeyTrait[];
}

export interface B2BData {
  firmographics: B2BFirmographics;
  traits: B2BTraits;
}
