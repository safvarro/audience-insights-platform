"use client";

import { AudienceTable } from "@/components/dashboard/audience-table";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { TableSkeleton } from "@/components/ui/data-card";
import { DomainBadge, LiftBadge } from "@/components/ui/domain-badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { transformSegmentTraits } from "@/lib/transformers/traits";
import { useExpandableCard } from "@/hooks/use-expandable-card";
import { cn } from "@/lib/utils";
import type { ExclusionSignal, ICPData } from "@/types/api";
import { Info, Maximize2, Minimize2 } from "lucide-react";
import { useMemo } from "react";

interface AIAudienceSectionProps {
  audiences: Array<{ name: string; purchases: number; revenue: number; description: string }>;
  isLoadingAudiences: boolean;
  selectedAudience: string;
  onSelectAudience: (name: string) => void;
  segment: string;
  icpData: ICPData | undefined;
  isLoading: boolean;
  segmentIcpData: ICPData | undefined;
  isLoadingClusters: boolean;
}

export function AIAudienceSection({
  audiences,
  isLoadingAudiences,
  selectedAudience,
  onSelectAudience,
  segment,
  icpData,
  isLoading,
  segmentIcpData,
  isLoadingClusters,
}: AIAudienceSectionProps) {
  const persona = icpData?.personas?.[0];
  const segmentTraits = useMemo(() => transformSegmentTraits(segmentIcpData), [segmentIcpData]);
  const exclusionSignals = segmentIcpData?.icp_analysis?.exclusion_signals ?? [];

  const sortedAudiences = useMemo(
    () =>
      [...audiences]
        .filter((a) => a.name !== "Unknown")
        .sort((a, b) => b.revenue - a.revenue),
    [audiences],
  );

  const allAudiences = useMemo(
    () =>
      [...audiences].sort((a, b) => {
        if (a.name === "Unknown") return 1;
        if (b.name === "Unknown") return -1;
        return b.revenue - a.revenue;
      }),
    [audiences],
  );

  const isLoadingSignals = isLoading || isLoadingClusters;
  const hasSignalData = !!persona || segmentTraits.length > 0 || exclusionSignals.length > 0;

  return (
    <div className="space-y-5">
      <Card data-onboarding="ai-audience-section">
        <CardHeader>
          <CardTitle>{segment} Audiences</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoadingAudiences ? (
            <TableSkeleton rows={5} />
          ) : (
            <AudienceTable
              audiences={allAudiences}
              selectedAudience={selectedAudience}
              onSelectAudience={onSelectAudience}
              simplified
            />
          )}
        </CardContent>
      </Card>

      {isLoadingSignals ? (
        <AIAudienceSkeleton />
      ) : !hasSignalData ? (
        <Card>
          <CardContent className="py-8">
            <p className="text-muted-foreground text-center">No audience data available.</p>
          </CardContent>
        </Card>
      ) : (
        <div data-onboarding="ai-audience-signals">
          <SignalsCard
            selectedAudience={selectedAudience}
            onSelectAudience={onSelectAudience}
            audiences={sortedAudiences}
            persona={persona}
            isLoadingAudience={isLoading}
            segmentTraits={segmentTraits}
            exclusionSignals={exclusionSignals}
            isLoadingSegment={isLoadingClusters}
          />
        </div>
      )}
    </div>
  );
}

// ─── Private components ───────────────────────────────────────────────────────

interface SignalsCardProps {
  selectedAudience: string;
  onSelectAudience: (name: string) => void;
  audiences: Array<{ name: string; revenue: number }>;
  persona: ICPData["personas"][0] | undefined;
  isLoadingAudience: boolean;
  segmentTraits: ReturnType<typeof transformSegmentTraits>;
  exclusionSignals: ExclusionSignal[];
  isLoadingSegment: boolean;
}

function SignalsCard({
  selectedAudience,
  onSelectAudience,
  audiences,
  persona,
  isLoadingAudience,
  segmentTraits,
  exclusionSignals,
  isLoadingSegment,
}: SignalsCardProps) {
  const selectedView = selectedAudience || "segment";
  const isSegmentView = selectedView === "segment";
  const isLoading = isSegmentView ? isLoadingSegment : isLoadingAudience;

  const traits = persona?.key_traits ?? [];
  const overRepresented = segmentTraits.filter((t) => !t.isUnderRepresented);
  const underRepresented = segmentTraits.filter((t) => t.isUnderRepresented);

  const { isExpanded, toggle, cardRef } = useExpandableCard();
  const ExpandIcon = isExpanded ? Minimize2 : Maximize2;

  return (
    <Card ref={cardRef} className={cn("transition-all duration-300 ease-out", isExpanded && "h-[90vh]")}>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Signals</CardTitle>
        <div className="flex items-center gap-2">
          <Select
            value={selectedView}
            onValueChange={(value) => onSelectAudience(value === "segment" ? "" : value)}
          >
            <SelectTrigger className="w-48">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="segment">Segment</SelectItem>
              <SelectSeparator />
              {audiences.map((a) => (
                <SelectItem key={a.name} value={a.name}>
                  {a.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <button
            type="button"
            onClick={toggle}
            className={cn(
              "flex h-8 w-8 items-center justify-center rounded-md border border-transparent text-muted-foreground transition-colors",
              "hover:bg-primary/10 hover:text-primary hover:border-primary/30",
              isExpanded && "bg-primary/10 text-primary border-primary/30",
            )}
          >
            <ExpandIcon className="h-4 w-4" />
          </button>
        </div>
      </CardHeader>

      <CardContent className={cn(isExpanded && "flex-1 overflow-hidden")}>
        {isLoading ? (
          <TableSkeleton rows={5} />
        ) : isSegmentView ? (
          <SegmentSignalsContent
            overRepresented={overRepresented}
            underRepresented={underRepresented}
            exclusionSignals={exclusionSignals}
            isExpanded={isExpanded}
          />
        ) : traits.length === 0 ? (
          <p className="text-muted-foreground">No signals available.</p>
        ) : (
          <TraitsTable traits={traits} isExpanded={isExpanded} />
        )}
      </CardContent>
    </Card>
  );
}

function TraitsTable({ traits, isExpanded }: { traits: NonNullable<ICPData["personas"]>[0]["key_traits"]; isExpanded?: boolean }) {
  return (
    <div className="overflow-x-auto overflow-y-auto custom-scrollbar" style={{ maxHeight: isExpanded ? "calc(90vh - 120px)" : "400px" }}>
      <table className="w-full">
        <TraitsTableHead />
        <tbody>
          {traits.map((trait, index) => (
            <tr key={`${trait.domain}-${trait.name}-${trait.value}`} className="border-b last:border-0">
              <td className="py-3 pr-4 font-semibold">{index + 1}</td>
              <td className="py-3 pr-4"><DomainBadge domain={trait.domain} /></td>
              <td className="py-3 pr-4">{trait.name}</td>
              <td className="py-3 pr-4">{trait.value}</td>
              <InsightCell insight={trait.insight} />
              <td className="py-3 text-right"><LiftBadge lift={trait.lift} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SegmentSignalsContent({
  overRepresented,
  underRepresented,
  exclusionSignals,
  isExpanded,
}: {
  overRepresented: ReturnType<typeof transformSegmentTraits>;
  underRepresented: ReturnType<typeof transformSegmentTraits>;
  exclusionSignals: ExclusionSignal[];
  isExpanded?: boolean;
}) {
  const hasContent = overRepresented.length > 0 || underRepresented.length > 0 || exclusionSignals.length > 0;

  if (!hasContent) {
    return <p className="text-muted-foreground">No signals available.</p>;
  }

  return (
    <div className="overflow-x-auto overflow-y-auto custom-scrollbar" style={{ maxHeight: isExpanded ? "calc(90vh - 120px)" : "400px" }}>
      <table className="w-full">
        <TraitsTableHead />
        <tbody>
          {overRepresented.map((trait, index) => (
            <tr
              key={`over-${trait.rank}`}
              className={cn(
                "border-b",
                index === overRepresented.length - 1 &&
                  (underRepresented.length > 0 || exclusionSignals.length > 0) &&
                  "border-0",
              )}
            >
              <td className="py-3 pr-4 font-semibold">{trait.rank}</td>
              <td className="py-3 pr-4"><DomainBadge domain={trait.domain} /></td>
              <td className="py-3 pr-4">{trait.name}</td>
              <td className="py-3 pr-4">{trait.value}</td>
              <InsightCell insight={trait.insight} />
              <td className="py-3 text-right"><LiftBadge lift={trait.lift} /></td>
            </tr>
          ))}

          {underRepresented.length > 0 && (
            <SectionDivider label="Negative Traits" />
          )}

          {underRepresented.map((trait, index) => (
            <tr
              key={`under-${trait.rank}`}
              className={cn(
                "border-b",
                index === underRepresented.length - 1 && exclusionSignals.length > 0
                  ? "border-0"
                  : "last:border-0",
              )}
            >
              <td className="py-3 pr-4 font-semibold">{trait.rank}</td>
              <td className="py-3 pr-4"><DomainBadge domain={trait.domain} /></td>
              <td className="py-3 pr-4">{trait.name}</td>
              <td className="py-3 pr-4">{trait.value}</td>
              <InsightCell insight={trait.insight} />
              <td className="py-3 text-right"><LiftBadge lift={trait.lift} /></td>
            </tr>
          ))}

          {exclusionSignals.length > 0 && (
            <SectionDivider label="Exclusion Signals" />
          )}

          {exclusionSignals.map((signal) => (
            <tr key={`excl-${signal.domain}-${signal.name}-${signal.value}`} className="border-b last:border-0">
              <td className="py-3 pr-4 font-semibold">—</td>
              <td className="py-3 pr-4"><DomainBadge domain={signal.domain} /></td>
              <td className="py-3 pr-4">{signal.name}</td>
              <td className="py-3 pr-4">{signal.value}</td>
              <InsightCell insight={signal.insight} />
              <td className="py-3 text-right">
                <span className="inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium bg-red-100 text-red-700">
                  {(signal.inverse_lift ?? 0).toFixed(2)}x
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TraitsTableHead() {
  return (
    <thead className="sticky top-0 bg-card z-10">
      <tr className="border-b text-left text-sm text-muted-foreground">
        <th className="pb-3 pr-4 w-16">Rank</th>
        <th className="pb-3 pr-4 w-32">Domain</th>
        <th className="pb-3 pr-4">Trait Name</th>
        <th className="pb-3 pr-4">Value</th>
        <th className="pb-3 pr-4 text-center">Insight</th>
        <th className="pb-3 text-right">Lift</th>
      </tr>
    </thead>
  );
}

function InsightCell({ insight }: { insight?: string }) {
  return (
    <td className="py-3 pr-4 text-center">
      {insight ? (
        <Tooltip>
          <TooltipTrigger asChild>
            <Info className="h-4 w-4 text-muted-foreground inline-block cursor-help" />
          </TooltipTrigger>
          <TooltipContent
            side="top"
            showArrow={false}
            className="max-w-xs bg-white/80 text-foreground border border-border/50 shadow-lg backdrop-blur-sm"
          >
            {insight}
          </TooltipContent>
        </Tooltip>
      ) : (
        <span className="text-muted-foreground text-xs">—</span>
      )}
    </td>
  );
}

function SectionDivider({ label }: { label: string }) {
  return (
    <tr>
      <td colSpan={6} className="py-3">
        <div className="border-t-2 border-dashed border-muted-foreground/30 relative">
          <span className="absolute left-1/2 -translate-x-1/2 -translate-y-1/2 bg-card px-3 text-xs text-muted-foreground font-medium">
            {label}
          </span>
        </div>
      </td>
    </tr>
  );
}

function AIAudienceSkeleton() {
  return (
    <Card>
      <CardHeader>
        <Skeleton className="h-6 w-40" />
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="flex items-center gap-4">
              <Skeleton className="h-4 w-8" />
              <Skeleton className="h-5 w-20" />
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-4 w-4" />
              <Skeleton className="h-5 w-14 ml-auto" />
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
