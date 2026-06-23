import type { Cluster, ICPData, KeyTrait, StadiumDistanceData } from "@/types/api";
import type { UpsellCategory } from "@/components/dashboard/charts/upsell-bar-chart";
import type { B2BData, B2BFirmographics } from "@/types/b2b";
import { formatTraitName, type TransformedTrait } from "./traits";

// --- extractB2BData: derive B2BData from the raw ICP response ---

type DistributionRecord = Record<string, { count: number; percentage: string }>;

function parsePercentage(pctStr: string): number {
  return parseFloat(pctStr.replace("%", "")) || 0;
}

function distributionToArray(
  dist: DistributionRecord | undefined,
  mapFn: (key: string, pct: number) => { band: string; percentage: number },
) {
  if (!dist) return [];
  return Object.entries(dist).map(([key, val]) => mapFn(key, parsePercentage(val.percentage)));
}

function extractTopIndustries(
  industryData: { top_industries?: DistributionRecord } | undefined,
): B2BFirmographics["top_industries"] {
  if (!industryData?.top_industries) return [];
  return Object.entries(industryData.top_industries)
    .map(([name, val]) => ({
      name,
      percentage: parsePercentage(val.percentage),
    }))
    .sort((a, b) => b.percentage - a.percentage);
}

function extractHiringSignals(
  hiringData: Record<string, unknown> | undefined,
): B2BFirmographics["hiring_signals"] {
  if (!hiringData) return [];
  const deptMap: Record<string, string> = {
    pct_hiring_sales: "Sales",
    pct_hiring_marketing: "Marketing",
    pct_hiring_business_development: "Business Development",
    pct_hiring_account_executive: "Account Executive",
    pct_hiring_customer_success: "Customer Success",
    pct_hiring_demand_generation: "Demand Generation",
    pct_hiring_it: "IT",
    pct_hiring_devops: "DevOps",
    pct_hiring_operations: "Operations",
  };

  return Object.entries(deptMap)
    .filter(([key]) => hiringData[key])
    .map(([key, department]) => ({
      department,
      open_positions: Math.round(parsePercentage(hiringData[key] as string)),
      trend: "stable" as const,
    }))
    .sort((a, b) => b.open_positions - a.open_positions);
}

function extractDigitalSignals(
  techData: Record<string, unknown> | undefined,
  socialData: { avg_linkedin_followers?: number; pct_active_on_linkedin?: string } | undefined,
  avgMonthlyWebVisits: number | undefined,
): B2BFirmographics["digital_signals"] {
  const adSpend: B2BFirmographics["digital_signals"]["ad_spend"] = [];

  if (techData?.abm_tech && typeof techData.abm_tech === "object") {
    const abm = techData.abm_tech as DistributionRecord;
    Object.entries(abm).forEach(([bucket, val]) => {
      adSpend.push({ bucket, percentage: parsePercentage(val.percentage) });
    });
  }

  return {
    web_traffic: {
      value: avgMonthlyWebVisits
        ? avgMonthlyWebVisits >= 1_000_000
          ? `${(avgMonthlyWebVisits / 1_000_000).toFixed(1)}M`
          : `${(avgMonthlyWebVisits / 1000).toFixed(1)}K`
        : "N/A",
      trend: "stable",
    },
    ad_spend: adSpend,
    linkedin_followers: {
      value: socialData?.avg_linkedin_followers
        ? `${(socialData.avg_linkedin_followers / 1000).toFixed(1)}K`
        : "N/A",
      trend: "stable",
    },
  };
}

function extractGeoSplit(
  geoConcentration: DistributionRecord | undefined,
): B2BFirmographics["geo_split"] {
  if (!geoConcentration) return { local_pct: 0, regional_pct: 0, national_pct: 0 };

  let localPct = 0;
  let regionalPct = 0;
  let nationalPct = 0;

  for (const [key, val] of Object.entries(geoConcentration)) {
    const pct = parsePercentage(val.percentage);
    const lower = key.toLowerCase();
    if (lower.includes("local") || lower.includes("san diego") || lower.includes("san francisco")) {
      localPct += pct;
    } else if (lower.includes("out of state")) {
      nationalPct += pct;
    } else {
      regionalPct += pct;
    }
  }

  return { local_pct: Math.round(localPct), regional_pct: Math.round(regionalPct), national_pct: Math.round(nationalPct) };
}

function extractRoleClusters(
  roleData: Record<string, DistributionRecord> | undefined,
): B2BFirmographics["role_clusters"] {
  if (!roleData) return [];

  const roleLabelMap: Record<string, string> = {
    marketing_role_count_distribution: "Marketing",
    sales_role_count_distribution: "Sales",
    business_development_role_count_distribution: "Business Dev",
    customer_success_role_count_distribution: "Customer Success",
    engineer_role_count_distribution: "Engineering",
    it_role_count_distribution: "IT",
    devops_role_count_distribution: "DevOps",
    operations_role_count_distribution: "Operations",
  };

  return Object.entries(roleLabelMap)
    .filter(([key]) => roleData[key])
    .map(([key, role]) => {
      const dist = roleData[key];
      // Sum medium + large as the "active" percentage
      const medPct = dist?.medium ? parsePercentage(dist.medium.percentage) : 0;
      const lgPct = dist?.large ? parsePercentage(dist.large.percentage) : 0;
      return { role, percentage: Math.round(medPct + lgPct) };
    })
    .sort((a, b) => b.percentage - a.percentage);
}

function extractGrowthState(
  growthData: Record<string, { count: number; percentage: string }> | undefined,
): B2BFirmographics["growth_state"] {
  if (!growthData) return { actively_hiring_pct: 0, growth_era_pct: 0 };

  const hiringPct = growthData.companies_with_recent_funding_and_active_hiring
    ? parsePercentage(growthData.companies_with_recent_funding_and_active_hiring.percentage)
    : 0;
  const growthPct = growthData.companies_expanding_sales_and_marketing
    ? parsePercentage(growthData.companies_expanding_sales_and_marketing.percentage)
    : 0;

  return { actively_hiring_pct: Math.round(hiringPct), growth_era_pct: Math.round(growthPct) };
}

function extractDistanceData(
  hqDistanceData: Record<string, Record<string, unknown>> | undefined,
): Record<string, StadiumDistanceData> {
  if (!hqDistanceData) return {};
  const result: Record<string, StadiumDistanceData> = {};

  for (const [key, raw] of Object.entries(hqDistanceData)) {
    result[key] = {
      stadium_name: (raw.stadium_name as string) ?? key,
      stadium_address: (raw.stadium_address as string) ?? "",
      distance_ranges: (raw.distance_ranges as Record<string, { count: number; percentage: string }>) ?? {},
      without_distance: (raw.without_distance as number) ?? 0,
      with_valid_distance: (raw.with_valid_distance as number) ?? 0,
      total_in_category: (raw.total_in_category as number) ?? (raw.total_in_segment as number) ?? 0,
      min_distance_miles: (raw.min_distance_miles as number) ?? 0,
      max_distance_miles: (raw.max_distance_miles as number) ?? 0,
      mean_distance_miles: (raw.mean_distance_miles as number) ?? 0,
      median_distance_miles: (raw.median_distance_miles as number) ?? 0,
    };
  }

  return result;
}

function extractTraits(
  clusters: Cluster[] | undefined,
): { business_traits: KeyTrait[]; decision_maker_traits: KeyTrait[] } {
  if (!clusters?.length) return { business_traits: [], decision_maker_traits: [] };

  const businessDomains = new Set(["about", "funding", "hiring", "techstack", "industry"]);
  const business: KeyTrait[] = [];
  const decisionMaker: KeyTrait[] = [];

  for (const c of clusters) {
    if (c.under_represented) continue;
    const trait: KeyTrait = {
      lift: c.lift,
      name: c.name,
      value: c.value,
      domain: c.domain,
      insight: c.insight ?? "",
      cluster_hash: c.cluster_hash,
    };
    if (businessDomains.has(c.domain)) {
      business.push(trait);
    } else {
      decisionMaker.push(trait);
    }
  }

  return {
    business_traits: business.sort((a, b) => b.lift - a.lift),
    decision_maker_traits: decisionMaker.sort((a, b) => b.lift - a.lift),
  };
}

export function extractB2BData(icpData: ICPData | undefined): B2BData | undefined {
  if (!icpData?.enriched_insights) return undefined;

  const ei = icpData.enriched_insights;

  // Check for B2B-specific fields — if none exist, this is a B2C response
  if (!ei.company_overview && !ei.role_counts && !ei.industry?.top_industries) {
    return undefined;
  }

  const traits = extractTraits(icpData.clusters);

  return {
    firmographics: {
      top_industries: extractTopIndustries(ei.industry),
      distance_from_stadium: extractDistanceData(
        icpData.hq_distance_data as Record<string, Record<string, unknown>> | undefined,
      ),
      hiring_signals: extractHiringSignals(ei.hiring_signals),
      digital_signals: extractDigitalSignals(ei.techstack, ei.social_presence, ei.avg_monthly_web_visits),
      company_size: distributionToArray(
        ei.company_overview?.employee_count_distribution,
        (key, pct) => ({ band: key, percentage: pct }),
      ),
      revenue_range: distributionToArray(
        ei.company_overview?.revenue_distribution,
        (key, pct) => ({ band: key, percentage: pct }),
      ),
      growth_state: extractGrowthState(ei.growth_signals),
      geo_split: extractGeoSplit(
        (ei.firmographics as unknown as Record<string, unknown>)?.geographic_concentration as DistributionRecord | undefined,
      ),
      role_clusters: extractRoleClusters(ei.role_counts),
    },
    traits,
  };
}

export function transformB2BTraits(traits: KeyTrait[]): TransformedTrait[] {
  return [...traits]
    .sort((a, b) => b.lift - a.lift)
    .map((trait, index) => ({
      rank: index + 1,
      domain: trait.domain.toUpperCase(),
      name: formatTraitName(trait.name),
      value: trait.value,
      insight: trait.insight,
      lift: trait.lift,
    }));
}

export function transformIndustries(
  data: B2BFirmographics["top_industries"],
): UpsellCategory[] {
  return data.map((item) => ({
    name: item.name,
    percentage: item.percentage,
  }));
}

export function transformRoleClusters(
  data: B2BFirmographics["role_clusters"],
): UpsellCategory[] {
  return data.map((item) => ({
    name: item.role,
    percentage: item.percentage,
  }));
}

export function transformCompanySize(
  data: B2BFirmographics["company_size"],
): UpsellCategory[] {
  return data
    .map((item) => ({
      name: item.band,
      percentage: item.percentage,
    }))
    .sort((a, b) => {
      const lower = (s: string) => parseInt(s.match(/\d+/)?.[0] ?? "0");
      return lower(b.name) - lower(a.name);
    });
}

export function transformRevenueRange(
  data: B2BFirmographics["revenue_range"],
): UpsellCategory[] {
  return data
    .map((item) => ({
      name: item.band,
      percentage: item.percentage,
    }))
    .sort((a, b) => {
      const toNum = (s: string) => {
        if (s.startsWith("<")) return -Infinity;
        const match = s.match(/([\d.]+)\s*(B|M|K)?/i);
        if (!match) return 0;
        const val = parseFloat(match[1]);
        const unit = (match[2] || "").toUpperCase();
        if (unit === "B") return val * 1000;
        if (unit === "K") return val / 1000;
        return val;
      };
      return toNum(b.name) - toNum(a.name);
    });
}

export function transformAdSpend(
  data: B2BFirmographics["digital_signals"]["ad_spend"],
): UpsellCategory[] {
  return data
    .map((item) => ({
      name: item.bucket,
      percentage: item.percentage,
    }))
    .sort((a, b) => {
      const isNoneA = a.name.toLowerCase().includes("none");
      const isNoneB = b.name.toLowerCase().includes("none");
      if (isNoneA !== isNoneB) return isNoneA ? 1 : -1;
      return b.percentage - a.percentage;
    });
}

export function transformHiringSignals(
  data: B2BFirmographics["hiring_signals"],
) {
  return [...data].sort((a, b) => b.open_positions - a.open_positions);
}
