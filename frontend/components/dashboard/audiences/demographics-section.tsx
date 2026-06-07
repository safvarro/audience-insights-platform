"use client";

import { AgeDistributionChart } from "@/components/dashboard/charts/age-distribution-chart";
import { GenderDistributionChart } from "@/components/dashboard/charts/gender-distribution-chart";
import { MaritalStatusChart } from "@/components/dashboard/charts/marital-status-chart";
import { UpsellBarChart } from "@/components/dashboard/charts/upsell-bar-chart";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DataCard } from "@/components/ui/data-card";
import { ProgressBar } from "@/components/ui/progress-bar";
import { Skeleton } from "@/components/ui/skeleton";
import { EMPTY_STATE_MESSAGES } from "@/constants/messages";
import {
  hasEducationData,
  hasFinancialData,
  hasInterestsData,
  hasMaritalStatusData,
  hasStadiumDistanceData,
} from "@/lib/card-visibility";
import {
  extractIncomeLevel,
  extractTopInterestsWithPercent,
  sortDistributionByPercentage,
  transformAgeDistribution,
  transformGenderDistribution,
  type InterestWithPercent,
} from "@/lib/transformers";
import { cn } from "@/lib/utils";
import type { ICPData, StadiumDistanceData } from "@/types/api";
import { useMemo } from "react";

interface DemographicsSectionProps {
  icpData: ICPData | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  hideStadiumDistance?: boolean;
  title?: string;
  compact?: boolean;
}

export function DemographicsSection({
  icpData,
  isLoading,
  hasAudience,
  hideStadiumDistance = false,
  title,
  compact = false,
}: DemographicsSectionProps) {
  const ageData = useMemo(() => transformAgeDistribution(icpData), [icpData]);

  const genderData = useMemo(
    () => transformGenderDistribution(icpData),
    [icpData],
  );

  const incomeLevel = useMemo(() => extractIncomeLevel(icpData), [icpData]);

  const topInterests = useMemo(
    () => extractTopInterestsWithPercent(icpData),
    [icpData],
  );

  // Early return when no audience is selected - placed after hooks
  if (!hasAudience) {
    return null;
  }

  const showLoading = isLoading && hasAudience;

  // Age + Gender row (main layout, loading-optimistic)
  const hasAge = hasAudience ? (isLoading || (ageData && ageData.length > 0)) : true;
  const hasGender = hasAudience ? (isLoading || (genderData && genderData.length > 0)) : true;
  const showAgeGenderRow = hasAge || hasGender;
  const ageGenderCount = [hasAge, hasGender].filter(Boolean).length;
  const ageGenderRowCols = ageGenderCount === 2 ? "grid-cols-2" : "grid-cols-1";

  // Distance + Financial/Marital row (loading-optimistic)
  const hasDistance = hideStadiumDistance
    ? false
    : (hasAudience ? (isLoading || hasStadiumDistanceData(icpData)) : true);
  const hasFinancial = hasAudience ? (isLoading || hasFinancialData(icpData)) : true;
  const hasMarital = hasAudience ? (isLoading || hasMaritalStatusData(icpData)) : true;
  const showFinancialMaritalStack = hasFinancial || hasMarital;
  const distanceRowSlotCount = [hasDistance, showFinancialMaritalStack].filter(Boolean).length;
  const showDistanceRow = distanceRowSlotCount > 0;
  const distanceRowCols = distanceRowSlotCount === 2 ? "grid-cols-2" : "grid-cols-1";

  // Row: Education + Interests (loading-optimistic)
  const hasEducation = hasAudience ? (isLoading || hasEducationData(icpData)) : true;
  const hasInterests = hasAudience ? (isLoading || hasInterestsData(icpData)) : true;
  const showEducationRow = hasEducation || hasInterests;
  const educationRowCols = hasEducation && hasInterests ? "grid-cols-2" : "grid-cols-1";

  const hasAnyDemographics =
    showAgeGenderRow ||
    showDistanceRow ||
    showEducationRow;

  if (!showLoading && !hasAnyDemographics) {
    return null;
  }

  return (
    <>
      <h2 className="text-2xl font-semibold">{title ?? "Demographics"}</h2>
      <div className="grid grid-cols-4 gap-5">
        {/* Age + Gender row (main layout only) */}
        {!compact && showAgeGenderRow && (
          <div className={cn("col-span-4 grid gap-5", ageGenderRowCols)}>
            {hasAge && (
              <AgeDistributionCard
                data={ageData}
                isLoading={showLoading}
                hasAudience={hasAudience}
              />
            )}
            {hasGender && (
              <GenderDistributionCard
                data={genderData}
                isLoading={showLoading}
                hasAudience={hasAudience}
              />
            )}
          </div>
        )}

        {/* Compact layout keeps Age+Gender at fixed col-span-2 */}
        {compact && (
          <>
            <AgeDistributionCard
              data={ageData}
              isLoading={showLoading}
              hasAudience={hasAudience}
              className="col-span-2"
            />
            <GenderDistributionCard
              data={genderData}
              isLoading={showLoading}
              hasAudience={hasAudience}
              className="col-span-2"
            />
          </>
        )}

        {/* Compact layout: Marital + Education side-by-side */}
        {compact ? (
          <>
            {(hasFinancial || hasMarital || hasEducation) && (
              <div className="col-span-4 grid grid-cols-3 gap-5">
                {hasEducation && (
                  <EducationCard
                    educationLevels={
                      icpData?.enriched_insights?.demographics?.education_levels
                    }
                    isLoading={showLoading}
                    hasAudience={hasAudience}
                  />
                )}
                {hasFinancial && (
                  <FinancialIndicatorsCard
                    incomeLevel={incomeLevel}
                    homeOwnershipRate={
                      icpData?.enriched_insights?.household?.home_ownership_rate
                    }
                    isLoading={showLoading}
                    hasAudience={hasAudience}
                  />
                )}
                {hasMarital && (
                  <MaritalStatusCard
                    maritalStatus={
                      icpData?.enriched_insights?.demographics?.marital_status
                    }
                    isLoading={showLoading}
                    hasAudience={hasAudience}
                  />
                )}
              </div>
            )}
            {hasInterests && (
              <div className="col-span-4">
                <InterestsCard
                  interests={topInterests}
                  isLoading={showLoading}
                  hasAudience={hasAudience}
                />
              </div>
            )}
          </>
        ) : (
          <>
            {/* Distance + Financial/Marital stack — count-based reflow */}
            {showDistanceRow && (
              <div className={cn("col-span-4 grid gap-5", distanceRowCols)}>
                {/* Left: Distance from Stadium */}
                {hasDistance && (
                  <DistanceFromStadiumCard
                    stadiumsData={icpData?.stadium_distance_data}
                    isLoading={showLoading}
                    hasAudience={hasAudience}
                    className="h-full"
                  />
                )}

                {/* Right: Financial on top, Marital below */}
                {showFinancialMaritalStack && (
                  <div className="flex flex-col gap-5">
                    {hasFinancial && (
                      <FinancialIndicatorsCard
                        incomeLevel={incomeLevel}
                        homeOwnershipRate={
                          icpData?.enriched_insights?.household?.home_ownership_rate
                        }
                        isLoading={showLoading}
                        hasAudience={hasAudience}
                        className="flex-1"
                      />
                    )}
                    {hasMarital && (
                      <MaritalStatusCard
                        maritalStatus={
                          icpData?.enriched_insights?.demographics?.marital_status
                        }
                        isLoading={showLoading}
                        hasAudience={hasAudience}
                        className="flex-1"
                      />
                    )}
                  </div>
                )}
              </div>
            )}

            {showEducationRow && (
              <div className={cn("col-span-4 grid gap-5", educationRowCols)}>
                {hasEducation && (
                  <EducationCard
                    educationLevels={
                      icpData?.enriched_insights?.demographics?.education_levels
                    }
                    isLoading={showLoading}
                    hasAudience={hasAudience}
                  />
                )}

                {hasInterests && (
                  <InterestsCard
                    interests={topInterests}
                    isLoading={showLoading}
                    hasAudience={hasAudience}
                  />
                )}
              </div>
            )}
          </>
        )}
      </div>
    </>
  );
}

interface AgeDistributionCardProps {
  data: ReturnType<typeof transformAgeDistribution>;
  isLoading: boolean;
  hasAudience?: boolean;
  className?: string;
}

function AgeDistributionCard({
  data,
  isLoading,
  className,
}: AgeDistributionCardProps) {
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Age Distribution</CardTitle>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="h-48 flex items-center justify-center">
            <Skeleton className="h-full w-full" />
          </div>
        ) : data && data.length > 0 ? (
          <AgeDistributionChart data={data} />
        ) : (
          <p className="text-muted-foreground">
            {EMPTY_STATE_MESSAGES.selectAudienceDemographics}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

interface GenderDistributionCardProps {
  data: ReturnType<typeof transformGenderDistribution>;
  isLoading: boolean;
  hasAudience?: boolean;
  className?: string;
}

function GenderDistributionCard({
  data,
  isLoading,
  className,
}: GenderDistributionCardProps) {
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>Gender Distribution</CardTitle>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="h-48 flex items-center justify-center">
            <Skeleton className="h-full w-full" />
          </div>
        ) : data && data.length > 0 ? (
          <GenderDistributionChart data={data} />
        ) : (
          <p className="text-muted-foreground">
            {EMPTY_STATE_MESSAGES.selectAudienceDemographics}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

interface EducationCardProps {
  educationLevels:
    | ICPData["enriched_insights"]["demographics"]["education_levels"]
    | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  className?: string;
}

function EducationCard({ educationLevels, isLoading, hasAudience, className }: EducationCardProps) {
  const sortedLevels = useMemo(
    () => sortDistributionByPercentage(educationLevels, 4),
    [educationLevels],
  );

  return (
    <DataCard
      title="Education Level"
      isLoading={isLoading}
      isEmpty={sortedLevels.length === 0}
      emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudienceEducation}
      className={className}
      hideWhenEmpty
      hasAudience={hasAudience}
    >
      <div className="space-y-3">
        {sortedLevels.map(([level, data]) => (
          <ProgressBar
            key={level}
            value={data.percentage}
            color="blue"
            label={level}
          />
        ))}
      </div>
    </DataCard>
  );
}

interface FinancialIndicatorsCardProps {
  incomeLevel: string | null;
  homeOwnershipRate: string | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  className?: string;
}

function FinancialIndicatorsCard({
  incomeLevel,
  homeOwnershipRate,
  isLoading,
  hasAudience,
  className,
}: FinancialIndicatorsCardProps) {
  const isEmpty = !incomeLevel && !homeOwnershipRate;

  return (
    <DataCard
      title="Financial Indicators"
      subtitle="Income and home ownership"
      isLoading={isLoading}
      isEmpty={isEmpty}
      emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudienceIncome}
      className={className}
      hideWhenEmpty
      hasAudience={hasAudience}
    >
      <div className="space-y-3">
        <div className="bg-gray-100 rounded-md p-4 text-center">
          <span className="text-2xl font-semibold block">
            {incomeLevel || "—"}
          </span>
          <span className="text-sm text-muted-foreground">Income Level</span>
        </div>
        <div className="bg-gray-100 rounded-md p-4 text-center">
          <span className="text-2xl font-semibold block">
            {homeOwnershipRate || "—"}
          </span>
          <span className="text-sm text-muted-foreground">Home Ownership</span>
        </div>
      </div>
    </DataCard>
  );
}

interface DistanceFromStadiumCardProps {
  stadiumsData: Record<string, StadiumDistanceData> | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  className?: string;
}

function DistanceFromStadiumCard({ stadiumsData, isLoading, hasAudience, className }: DistanceFromStadiumCardProps) {
  const firstEntry = useMemo(() => {
    if (!stadiumsData) return null;
    const entries = Object.entries(stadiumsData);
    return entries.length > 0 ? entries[0][1] : null;
  }, [stadiumsData]);

  const sortedRanges = useMemo(() => {
    if (!firstEntry?.distance_ranges || typeof firstEntry.distance_ranges !== 'object') return [];
    return Object.entries(firstEntry.distance_ranges)
      .sort((a, b) => parseFloat(a[0]) - parseFloat(b[0]));
  }, [firstEntry]);

  return (
    <DataCard
      title="Distance from Stadium"
      isLoading={isLoading}
      isEmpty={!firstEntry}
      emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudienceStadiumDistance}
      className={cn(className, "[&>[data-slot=card-content]]:flex-1 [&>[data-slot=card-content]]:flex [&>[data-slot=card-content]]:flex-col")}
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
                <p className="text-lg font-semibold whitespace-nowrap">{(firstEntry.mean_distance_miles ?? 0).toFixed(1)}</p>
                <p className="text-xs text-muted-foreground">Mean (mi)</p>
              </div>
              <div className="text-center">
                <p className="text-lg font-semibold whitespace-nowrap">{(firstEntry.median_distance_miles ?? 0).toFixed(1)}</p>
                <p className="text-xs text-muted-foreground">Median (mi)</p>
              </div>
              <div className="text-center">
                <p className="text-lg font-semibold whitespace-nowrap">{(firstEntry.min_distance_miles ?? 0).toFixed(1)}</p>
                <p className="text-xs text-muted-foreground">Min (mi)</p>
              </div>
              <div className="text-center">
                <p className="text-lg font-semibold whitespace-nowrap">{(firstEntry.max_distance_miles ?? 0).toFixed(1)}</p>
                <p className="text-xs text-muted-foreground">Max (mi)</p>
              </div>
            </div>

            <p className="text-xs text-muted-foreground text-center mt-3">
              Based on {(firstEntry.with_valid_distance ?? 0).toLocaleString()} of {(firstEntry.total_in_category ?? 0).toLocaleString()} profiles
            </p>
          </div>
        </div>
      )}
    </DataCard>
  );
}

interface MaritalStatusCardProps {
  maritalStatus:
    | ICPData["enriched_insights"]["demographics"]["marital_status"]
    | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  className?: string;
}

function MaritalStatusCard({
  maritalStatus,
  isLoading,
  hasAudience,
  className,
}: MaritalStatusCardProps) {
  const chartData = useMemo(() => {
    if (!maritalStatus) return [];
    return Object.entries(maritalStatus).map(([status, data]) => ({
      status,
      percentage: parseFloat(data.percentage),
    }));
  }, [maritalStatus]);

  return (
    <DataCard
      title="Marital Status"
      subtitle="Audience relationship status"
      isLoading={isLoading}
      isEmpty={chartData.length === 0}
      emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudienceMarital}
      className={className}
      hideWhenEmpty
      hasAudience={hasAudience}
    >
      <MaritalStatusChart data={chartData} />
    </DataCard>
  );
}

interface InterestsCardProps {
  interests: InterestWithPercent[];
  isLoading: boolean;
  hasAudience: boolean;
}

function InterestsCard({
  interests,
  isLoading,
  hasAudience,
}: InterestsCardProps) {
  return (
    <DataCard
      title="Top Interests"
      isLoading={isLoading}
      isEmpty={interests.length === 0}
      emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudienceInterests}
      hideWhenEmpty
      hasAudience={hasAudience}
    >
      <UpsellBarChart
        categories={interests.map((interest) => ({
          name: interest.name,
          percentage: parseFloat(interest.percentage) || 0,
        }))}
        color="green"
        maxHeight="220px"
      />
    </DataCard>
  );
}
