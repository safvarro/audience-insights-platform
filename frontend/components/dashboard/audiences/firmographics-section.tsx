"use client";

import { UpsellBarChart } from "@/components/dashboard/charts/upsell-bar-chart";
import { DataCard } from "@/components/ui/data-card";
import { EMPTY_STATE_MESSAGES } from "@/constants/messages";
import {
  transformAdSpend,
  transformCompanySize,
  transformHiringSignals,
  transformIndustries,
  transformRevenueRange,
  transformRoleClusters,
} from "@/lib/transformers/b2b";
import { cn } from "@/lib/utils";
import type { B2BData } from "@/types/b2b";
import { ArrowDown, ArrowRight, ArrowUp } from "lucide-react";
import { useMemo } from "react";

interface FirmographicsSectionProps {
  b2bData: B2BData | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  fallbackStadiumDistance?: Record<string, import("@/types/api").StadiumDistanceData>;
}

export function FirmographicsSection({
  b2bData,
  isLoading,
  hasAudience,
  fallbackStadiumDistance,
}: FirmographicsSectionProps) {
  const firmographics = b2bData?.firmographics;

  const industries = useMemo(
    () => (firmographics?.top_industries ? transformIndustries(firmographics.top_industries) : []),
    [firmographics?.top_industries],
  );

  const roles = useMemo(
    () => (firmographics?.role_clusters ? transformRoleClusters(firmographics.role_clusters) : []),
    [firmographics?.role_clusters],
  );

  const companySize = useMemo(
    () => (firmographics?.company_size ? transformCompanySize(firmographics.company_size) : []),
    [firmographics?.company_size],
  );

  const revenueRange = useMemo(
    () => (firmographics?.revenue_range ? transformRevenueRange(firmographics.revenue_range) : []),
    [firmographics?.revenue_range],
  );

  const adSpend = useMemo(
    () => (firmographics?.digital_signals?.ad_spend ? transformAdSpend(firmographics.digital_signals.ad_spend) : []),
    [firmographics?.digital_signals?.ad_spend],
  );

  const hiringSignals = useMemo(
    () => (firmographics?.hiring_signals ? transformHiringSignals(firmographics.hiring_signals) : []),
    [firmographics?.hiring_signals],
  );

  const distanceData = Object.keys(firmographics?.distance_from_stadium ?? {}).length > 0
    ? firmographics?.distance_from_stadium
    : fallbackStadiumDistance;

  const showLoading = isLoading && hasAudience;

  // Loading-optimistic visibility flags
  const hasIndustries = hasAudience ? (isLoading || industries.length > 0) : true;
  const hasRoles = hasAudience ? (isLoading || roles.length > 0) : true;
  const hasDistance = hasAudience
    ? (isLoading || Object.keys(distanceData ?? {}).length > 0)
    : true;
  const hasCompanySize = hasAudience ? (isLoading || companySize.length > 0) : true;
  const hasRevenue = hasAudience ? (isLoading || revenueRange.length > 0) : true;

  const hasGrowth = hasAudience
    ? (isLoading || !!firmographics?.growth_state || hiringSignals.length > 0)
    : true;

  const digitalSignals = firmographics?.digital_signals;
  const hasAdSpend = adSpend.length > 0;
  const hasDigitalSignalsData =
    hasAdSpend ||
    (digitalSignals?.linkedin_followers && digitalSignals.linkedin_followers.value !== "N/A") ||
    (digitalSignals?.web_traffic && digitalSignals.web_traffic.value !== "N/A");
  const hasDigitalSignals = hasAudience
    ? (isLoading || !!hasDigitalSignalsData)
    : true;

  const hasGeoSplit = hasAudience ? (isLoading || !!firmographics?.geo_split) : true;

  // Row 1: Industries + Roles
  const row1Count = [hasIndustries, hasRoles].filter(Boolean).length;
  const showRow1 = row1Count > 0;
  const row1Cols = row1Count === 2 ? "grid-cols-2" : "grid-cols-1";

  // Row 2: Distance + Company Size + Revenue Range
  const row2Count = [hasDistance, hasCompanySize, hasRevenue].filter(Boolean).length;
  const showRow2 = row2Count > 0;
  const row2Cols =
    row2Count === 3 ? "grid-cols-3"
    : row2Count === 2 ? "grid-cols-2"
    : "grid-cols-1";

  // Row 3: Growth & Hiring + Digital Signals + Geo Split
  const row3Count = [hasGrowth, hasDigitalSignals, hasGeoSplit].filter(Boolean).length;
  const showRow3 = row3Count > 0;
  const row3Cols =
    row3Count === 3 ? "grid-cols-3"
    : row3Count === 2 ? "grid-cols-2"
    : "grid-cols-1";

  const hasAnyFirmographics = showRow1 || showRow2 || showRow3;

  if (!hasAudience || (!isLoading && !hasAnyFirmographics)) {
    return null;
  }

  return (
    <>
      <h2 className="text-2xl font-semibold">Firmographics</h2>
      <div className="flex flex-col gap-5">
        {/* Row 1: Industries + Roles */}
        {showRow1 && (
          <div className={cn("grid gap-5", row1Cols)}>
            {hasIndustries && (
              <DataCard
                title="Top Industries"
                isLoading={showLoading}
                isEmpty={industries.length === 0}
                hideWhenEmpty
                hasAudience={hasAudience}
              >
                <UpsellBarChart categories={industries} color="blue" maxHeight="320px" />
              </DataCard>
            )}

            {hasRoles && (
              <DataCard
                title="Decision-Maker Roles"
                isLoading={showLoading}
                isEmpty={roles.length === 0}
                hideWhenEmpty
                hasAudience={hasAudience}
              >
                <UpsellBarChart categories={roles} color="green" maxHeight="320px" />
              </DataCard>
            )}
          </div>
        )}

        {/* Row 2: Distance + Company Size + Revenue */}
        {showRow2 && (
          <div className={cn("grid gap-5", row2Cols)}>
            {hasDistance && (
              <DistanceCard
                stadiumsData={distanceData}
                isLoading={showLoading}
                hasAudience={hasAudience}
              />
            )}

            {hasCompanySize && (
              <DataCard
                title="Company Size"
                isLoading={showLoading}
                isEmpty={companySize.length === 0}
                hideWhenEmpty
                hasAudience={hasAudience}
              >
                <UpsellBarChart categories={companySize} color="blue" />
              </DataCard>
            )}

            {hasRevenue && (
              <DataCard
                title="Revenue Range"
                isLoading={showLoading}
                isEmpty={revenueRange.length === 0}
                hideWhenEmpty
                hasAudience={hasAudience}
              >
                <UpsellBarChart categories={revenueRange} color="blue" />
              </DataCard>
            )}
          </div>
        )}

        {/* Row 3: Growth & Hiring + Digital Signals + Geo Split */}
        {showRow3 && (
          <div className={cn("grid gap-5", row3Cols)}>
            {hasGrowth && (
              <DataCard
                title="Growth & Hiring"
                isLoading={showLoading}
                isEmpty={!firmographics?.growth_state && hiringSignals.length === 0}
                hideWhenEmpty
                hasAudience={hasAudience}
              >
                <div className="space-y-5">
                  {firmographics?.growth_state && (
                    <div className="grid grid-cols-2 gap-4">
                      <StatItem
                        label="Actively Hiring"
                        value={`${firmographics.growth_state.actively_hiring_pct}%`}
                      />
                      <StatItem
                        label="In Growth Era"
                        value={`${firmographics.growth_state.growth_era_pct}%`}
                      />
                    </div>
                  )}
                  {hiringSignals.length > 0 && (
                    <div className="space-y-2 pt-3 border-t">
                      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
                        Open Roles by Dept
                      </p>
                      {hiringSignals.map((signal) => (
                        <div key={signal.department} className="flex items-center justify-between">
                          <span className="text-sm">{signal.department}</span>
                          <div className="flex items-center gap-1.5">
                            <span className="text-sm font-semibold">{signal.open_positions}</span>
                            <TrendIcon trend={signal.trend} />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </DataCard>
            )}

            {hasDigitalSignals && (
              <DataCard
                title="Digital Signals"
                isLoading={showLoading}
                isEmpty={!hasDigitalSignalsData}
                hideWhenEmpty
                hasAudience={hasAudience}
              >
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <StatItem
                      label="Avg. Web Traffic"
                      value={digitalSignals?.web_traffic?.value ?? "N/A"}
                      large
                    />
                    <StatItem
                      label="Avg. LinkedIn Followers"
                      value={digitalSignals?.linkedin_followers?.value ?? "N/A"}
                      large
                    />
                  </div>
                  {adSpend.length > 0 && (
                    <div className="space-y-2 pt-3 border-t">
                      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
                        Ad Spend Distribution
                      </p>
                      <UpsellBarChart categories={adSpend} color="blue" />
                    </div>
                  )}
                </div>
              </DataCard>
            )}

            {hasGeoSplit && (
              <GeoSplitCard
                geoSplit={firmographics?.geo_split}
                isLoading={showLoading}
                hasAudience={hasAudience}
              />
            )}
          </div>
        )}
      </div>
    </>
  );
}

// --- Sub-components ---

function TrendIcon({ trend }: { trend: "up" | "down" | "stable" }) {
  if (trend === "up") return <ArrowUp className="h-3.5 w-3.5 text-green-500" />;
  if (trend === "down") return <ArrowDown className="h-3.5 w-3.5 text-red-500" />;
  return <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" />;
}

interface StatItemProps {
  label: string;
  value: string;
  trend?: "up" | "down" | "stable";
  large?: boolean;
}

function StatItem({ label, value, trend, large }: StatItemProps) {
  return (
    <div>
      <p className="text-xs text-muted-foreground">{label}</p>
      <div className="flex items-center gap-1.5">
        <p className={large ? "text-2xl font-bold" : "text-lg font-semibold"}>
          {value}
        </p>
        {trend && <TrendIcon trend={trend} />}
      </div>
    </div>
  );
}

interface DistanceCardProps {
  stadiumsData: Record<string, import("@/types/api").StadiumDistanceData> | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  className?: string;
}

function DistanceCard({ stadiumsData, isLoading, hasAudience, className }: DistanceCardProps) {
  const firstEntry = useMemo(() => {
    if (!stadiumsData) return null;
    const entries = Object.entries(stadiumsData);
    return entries.length > 0 ? entries[0][1] : null;
  }, [stadiumsData]);

  const sortedRanges = useMemo(() => {
    if (!firstEntry?.distance_ranges || typeof firstEntry.distance_ranges !== "object") return [];
    return Object.entries(firstEntry.distance_ranges).sort(
      (a, b) => parseFloat(a[0]) - parseFloat(b[0]),
    );
  }, [firstEntry]);

  return (
    <DataCard
      title="Distance from Stadium"
      isLoading={isLoading}
      isEmpty={!firstEntry}
      emptyMessage={
        hasAudience
          ? EMPTY_STATE_MESSAGES.dataNotAvailable
          : EMPTY_STATE_MESSAGES.selectAudienceStadiumDistance
      }
      className={cn(
        className,
        "[&>[data-slot=card-content]]:flex-1 [&>[data-slot=card-content]]:flex [&>[data-slot=card-content]]:flex-col",
      )}
      hideWhenEmpty
      hasAudience={hasAudience}
    >
      {firstEntry && (
        <div className="flex flex-col flex-1">
          <div>
            <h4 className="font-medium text-base">{firstEntry.stadium_name}</h4>
            <p className="text-sm text-muted-foreground">{firstEntry.stadium_address}</p>
          </div>

          <div className="space-y-2 mt-3">
            {sortedRanges.map(([range, data]) => (
              <div key={range} className="space-y-1">
                <div className="flex justify-between items-baseline">
                  <span className="text-sm">{range}</span>
                  <span className="text-base font-semibold text-foreground">{data.percentage}</span>
                </div>
                <div className="h-3 bg-gray-100 rounded-full overflow-hidden">
                  <div
                    className="h-full rounded-full bg-blue-500"
                    style={{ width: data.percentage }}
                  />
                </div>
              </div>
            ))}
          </div>

          <div className="mt-auto">
            <div className="grid grid-cols-4 gap-2 pt-3 mt-3 border-t">
              <div className="text-center">
                <p className="text-lg font-semibold whitespace-nowrap">
                  {(firstEntry.mean_distance_miles ?? 0).toFixed(1)}
                </p>
                <p className="text-xs text-muted-foreground">Mean (mi)</p>
              </div>
              <div className="text-center">
                <p className="text-lg font-semibold whitespace-nowrap">
                  {(firstEntry.median_distance_miles ?? 0).toFixed(1)}
                </p>
                <p className="text-xs text-muted-foreground">Median (mi)</p>
              </div>
              <div className="text-center">
                <p className="text-lg font-semibold whitespace-nowrap">
                  {(firstEntry.min_distance_miles ?? 0).toFixed(1)}
                </p>
                <p className="text-xs text-muted-foreground">Min (mi)</p>
              </div>
              <div className="text-center">
                <p className="text-lg font-semibold whitespace-nowrap">
                  {(firstEntry.max_distance_miles ?? 0).toFixed(1)}
                </p>
                <p className="text-xs text-muted-foreground">Max (mi)</p>
              </div>
            </div>

            <p className="text-xs text-muted-foreground text-center mt-3">
              Based on {(firstEntry.with_valid_distance ?? 0).toLocaleString()} of{" "}
              {(firstEntry.total_in_category ?? 0).toLocaleString()} profiles
            </p>
          </div>
        </div>
      )}
    </DataCard>
  );
}
const GEO_COLORS = {
  Local: { hex: "#93C5FD", bg: "bg-blue-300" },
  Regional: { hex: "#C4B5FD", bg: "bg-violet-300" },
  National: { hex: "#FCD34D", bg: "bg-yellow-300" },
} as const;

interface GeoSplitCardProps {
  geoSplit: import("@/types/b2b").B2BFirmographics["geo_split"] | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  className?: string;
}

function GeoSplitCard({ geoSplit, isLoading, hasAudience, className }: GeoSplitCardProps) {
  if (!geoSplit && !isLoading) return null;

  const segments = geoSplit
    ? [
        { label: "Local", pct: geoSplit.local_pct, ...GEO_COLORS.Local },
        { label: "Regional", pct: geoSplit.regional_pct, ...GEO_COLORS.Regional },
        { label: "National", pct: geoSplit.national_pct, ...GEO_COLORS.National },
      ]
    : [];

  return (
    <DataCard
      title="Geo Split"
      isLoading={isLoading}
      isEmpty={!geoSplit}
      className={cn(
        className,
        "[&>[data-slot=card-content]]:flex-1 [&>[data-slot=card-content]]:flex [&>[data-slot=card-content]]:flex-col",
      )}
      hideWhenEmpty
      hasAudience={hasAudience}
    >
      <div className="flex flex-col flex-1 items-center">
        <div
          className="relative w-44 h-44 rounded-full mb-4"
          style={{
            background: `conic-gradient(${segments.map((seg, i) => {
              const start = segments.slice(0, i).reduce((sum, s) => sum + s.pct, 0);
              const end = start + seg.pct;
              return `${seg.hex} ${start}% ${end}%`;
            }).join(", ")})`,
          }}
        />

        <div className="space-y-2 w-full mt-auto">
          {segments.map((seg) => (
            <div key={seg.label} className="flex items-center gap-2">
              <div className={`w-3 h-3 rounded-full ${seg.bg}`} />
              <span className="text-sm text-muted-foreground">{seg.label}:</span>
              <span className="text-base font-semibold text-foreground">{seg.pct}%</span>
            </div>
          ))}
        </div>
      </div>
    </DataCard>
  );
}
