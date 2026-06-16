"use client";

import { DataCard } from "@/components/ui/data-card";
import { ProgressBar } from "@/components/ui/progress-bar";
import { EMPTY_STATE_MESSAGES } from "@/constants/messages";

interface AudienceOverlap {
  audienceName: string;
  percentage: number;
}

interface AudienceOverlapCardProps {
  overlaps: AudienceOverlap[];
  isLoading: boolean;
  hasAudience?: boolean;
  className?: string;
}

export function AudienceOverlapCard({
  overlaps,
  isLoading,
  hasAudience = false,
  className,
}: AudienceOverlapCardProps) {
  return (
    <DataCard
      title="Audience Overlap"
      subtitle="Shared audience percentage between segment"
      isLoading={isLoading}
      isEmpty={overlaps.length === 0}
      emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudienceOverlap}
      className={className}
      hideWhenEmpty
      hasAudience={hasAudience}
    >
      <div className="space-y-3">
        {overlaps.map((overlap) => (
          <ProgressBar
            key={overlap.audienceName}
            value={overlap.percentage}
            color="purple"
            label={overlap.audienceName}
          />
        ))}
      </div>
    </DataCard>
  );
}
