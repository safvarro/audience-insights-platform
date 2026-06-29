"use client";

import { useMemo } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DataCard } from "@/components/ui/data-card";
import { EMPTY_STATE_MESSAGES } from "@/constants/messages";
import { sortDistributionByPercentage } from "@/lib/transformers";
import type { ICPData } from "@/types/api";

interface SponsorshipSectionProps {
  icpData: ICPData | undefined;
  isLoading: boolean;
  hasAudience: boolean;
  selectedAudience: string;
}

export function SponsorshipSection({
  icpData,
  isLoading,
  hasAudience,
  selectedAudience,
}: SponsorshipSectionProps) {
  const showLoading = isLoading && hasAudience;
  const isCorporateSponsor = selectedAudience === "Corporate Sponsor";

  if (!isCorporateSponsor) {
    return null;
  }

  return (
    <>
      <h2 className="text-2xl font-semibold">Corporate Sponsorship Analysis</h2>
      <div className="grid grid-cols-3 gap-5">
        <CharitableBehaviorCard
          charitableBehavior={
            icpData?.enriched_insights?.behavioral?.charitable_behavior
          }
          isLoading={showLoading}
          hasAudience={hasAudience}
        />
        <SponsorCategoriesCard />
      </div>
    </>
  );
}

interface CharitableBehaviorCardProps {
  charitableBehavior:
    | ICPData["enriched_insights"]["behavioral"]["charitable_behavior"]
    | undefined;
  isLoading: boolean;
  hasAudience: boolean;
}

function CharitableBehaviorCard({
  charitableBehavior,
  isLoading,
  hasAudience,
}: CharitableBehaviorCardProps) {
  const topCauses = useMemo(
    () =>
      sortDistributionByPercentage(charitableBehavior?.top_causes_supported, 4),
    [charitableBehavior],
  );

  return (
    <DataCard
      title="Charitable Behavior"
      isLoading={isLoading}
      isEmpty={!charitableBehavior}
      emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudienceCharitable}
    >
      <div className="space-y-3">
        <DonorRateDisplay rate={charitableBehavior?.active_donor_rate} />
        <TopCausesDisplay causes={topCauses} />
      </div>
    </DataCard>
  );
}

interface DonorRateDisplayProps {
  rate: string | undefined;
}

function DonorRateDisplay({ rate }: DonorRateDisplayProps) {
  if (!rate) return null;

  return (
    <div className="flex justify-between items-center p-3 bg-gray-50 rounded-md">
      <span className="text-sm text-muted-foreground">Active Donor Rate</span>
      <span className="text-base font-semibold text-foreground">{rate}</span>
    </div>
  );
}

interface TopCausesDisplayProps {
  causes: Array<[string, { percentage: string }]>;
}

function TopCausesDisplay({ causes }: TopCausesDisplayProps) {
  if (causes.length === 0) return null;

  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">Top Causes Supported:</p>
      {causes.map(([cause, data]) => (
        <div key={cause} className="flex justify-between items-baseline">
          <span className="text-sm">{cause}</span>
          <span className="text-base font-semibold text-foreground">{data.percentage}</span>
        </div>
      ))}
    </div>
  );
}

function SponsorCategoriesCard() {
  return (
    <Card className="col-span-2">
      <CardHeader>
        <CardTitle>Sponsor Categories</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-muted-foreground">
          Category details are hidden in this deployment.
        </p>
      </CardContent>
    </Card>
  );
}
