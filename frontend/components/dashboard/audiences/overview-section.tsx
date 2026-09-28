"use client";

import { AudienceTable } from "@/components/dashboard/audience-table";
import { AudienceOverlapCard } from "@/components/dashboard/audiences/audience-overlap-card";
import { AffinityDonutChart } from "@/components/dashboard/charts/affinity-donut-chart";
import { RevenueLineChart, type SeriesConfig } from "@/components/dashboard/charts/revenue-line-chart";
import {
  UpsellBarChart,
  UpsellCategory,
} from "@/components/dashboard/charts/upsell-bar-chart";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { DataCard, TableSkeleton } from "@/components/ui/data-card";
import { DateRangePicker } from "@/components/ui/date-range-picker";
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
import { getAudienceColor } from "@/constants/colors";
import { EMPTY_STATE_MESSAGES } from "@/constants/messages";
import { useICPData, usePerPersonaTrendsData, useSegmentICPData, useTrendsData } from "@/hooks/use-audience-data";
import { useExpandableCard } from "@/hooks/use-expandable-card";
import type { TrendsGranularity } from "@/lib/api";
import {
  hasAudienceOverlapData,
  hasCrossSellData,
  hasFBData,
  hasMerchandiseData,
  hasUpsellData,
} from "@/lib/card-visibility";
import {
  extractMessageFlowSummary,
  extractSportsInterests,
  transformDecisionMakerSignals,
  transformLikelyObjections,
  transformMessageFlow,
  transformPurchaseMotivations,
  transformSegmentDecisionMakerTraits,
  transformSegmentTraits,
  transformTraits,
  type InterestWithPercent,
  type TransformedSegmentTrait,
} from "@/lib/transformers";
import { cn } from "@/lib/utils";
import type {
  ICPData,
  LikelyObjection,
  MessageFlowStep,
  PurchaseMotivation,
} from "@/types/api";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  Info,
  Layers,
  Maximize2,
  Minimize2,
  TrendingUp,
} from "lucide-react";
import { useMemo, useState } from "react";
import type { DateRange } from "react-day-picker";

function formatBuyers(count: number | undefined | null): string {
  if (count == null) {
    return "0";
  }
  if (count >= 1000) {
    return `${(count / 1000).toFixed(1)}K`;
  }
  return count.toString();
}

function formatCurrency(amount: number | undefined | null): string {
  if (amount == null) {
    return "$0";
  }
  return `$${amount}`;
}

interface OverviewSectionProps {
  audiences: Array<{ name: string; purchases: number; revenue: number; description: string }>;
  isLoadingAudiences: boolean;
  selectedAudience: string;
  onSelectAudience?: (name: string) => void;
  icpData: ICPData | undefined;
  isLoadingICP: boolean;
  segment: string;
  dateRange: DateRange | undefined;
  onDateRangeChange: (range: DateRange | undefined) => void;
}

export function OverviewSection({
  audiences,
  isLoadingAudiences,
  selectedAudience,
  onSelectAudience,
  icpData,
  isLoadingICP,
  segment,
  dateRange,
  onDateRangeChange,
}: OverviewSectionProps) {
  const hasAudience = !!selectedAudience;
  const showLoading = isLoadingICP && hasAudience;

  const upsellData = icpData?.upsell_likelihood;
  const crossSellData = icpData?.cross_sell_likelihood;
  const audienceOverlapData = icpData?.audience_overlap;
  const merchandiseData = icpData?.merchandise_affinity;
  const fbData = icpData?.food_beverage_affinity;

  const sportsInterests = useMemo(
    () => extractSportsInterests(icpData),
    [icpData],
  );

  // Visibility flags for conditional rendering (loading-optimistic)
  // Row 1: Upsell Likelihood (solo, full width)
  const hasUpsell = hasAudience ? (isLoadingICP || hasUpsellData(icpData)) : true;

  // Row 2: Merchandise + F&B
  const hasMerch = hasAudience ? (isLoadingICP || hasMerchandiseData(icpData)) : true;
  const hasFB = hasAudience ? (isLoadingICP || hasFBData(icpData)) : true;
  const showAffinityRow = hasMerch || hasFB;
  const affinityRowCols = hasMerch && hasFB ? "grid-cols-2" : "grid-cols-1";

  // Row 3: Audience Overlap + Sports Affinity + Cross-Sell Likelihood
  const hasOverlap = hasAudience ? (isLoadingICP || hasAudienceOverlapData(icpData)) : true;
  const hasSports = hasAudience ? (isLoadingICP || sportsInterests.length > 0) : true;
  const hasCrossSell = hasAudience ? (isLoadingICP || hasCrossSellData(icpData)) : true;
  const showTripleRow = hasOverlap || hasSports || hasCrossSell;
  const tripleRowCardCount = [hasOverlap, hasSports, hasCrossSell].filter(Boolean).length;
  const tripleRowCols = tripleRowCardCount === 3 ? "grid-cols-3" : tripleRowCardCount === 2 ? "grid-cols-2" : "grid-cols-1";

  // Transform upsell_likelihood to UpsellCategory[]
  const upsellCategories: UpsellCategory[] = useMemo(() => {
    if (!upsellData || typeof upsellData !== 'object' || Array.isArray(upsellData)) return [];
    return Object.entries(upsellData)
      .map(([name, pct]) => ({ name, percentage: parseFloat(pct) }))
      .sort((a, b) => b.percentage - a.percentage);
  }, [upsellData]);

  // Transform cross_sell_likelihood to UpsellCategory[]
  const crossSellCategories: UpsellCategory[] = useMemo(() => {
    if (!crossSellData || typeof crossSellData !== 'object' || Array.isArray(crossSellData)) return [];
    return Object.entries(crossSellData)
      .map(([name, pct]) => ({ name, percentage: parseFloat(pct) }))
      .sort((a, b) => b.percentage - a.percentage);
  }, [crossSellData]);

  // Transform audience_overlap to the format expected by AudienceOverlapCard
  const audienceOverlaps = useMemo(() => {
    if (!Array.isArray(audienceOverlapData)) return [];
    return audienceOverlapData
      .map((item) => ({
        audienceName: item.persona_name,
        percentage: item.overlap_percentage,
      }))
      .sort((a, b) => b.percentage - a.percentage);
  }, [audienceOverlapData]);

  return (
    <div className="grid grid-cols-3 gap-5">
      <AudienceTableCard
        audiences={audiences}
        isLoading={isLoadingAudiences}
        segment={segment}
        selectedAudience={selectedAudience}
        onSelectAudience={onSelectAudience}
        dateRange={dateRange}
        onDateRangeChange={onDateRangeChange}
      />

      <TraitAnalysisCard
        audiences={audiences}
        segment={segment}
        selectedAudience={selectedAudience}
        onSelectAudience={onSelectAudience}
      />

      {hasAudience && (
        <>
          {hasUpsell && (
            <div className="col-span-3">
              <DataCard
                title="Upsell Likelihood"
                subtitle="Exposure to other purchase categories"
                isLoading={showLoading}
                isEmpty={!hasAudience || upsellCategories.length === 0}
                emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudience}
                hideWhenEmpty
                hasAudience={hasAudience}
              >
                <UpsellBarChart categories={upsellCategories} />
              </DataCard>
            </div>
          )}

          {showAffinityRow && (
            <div className={cn("col-span-3 grid gap-5", affinityRowCols)}>
              {hasMerch && (
                <DataCard
                  title="Merchandise Purchasing Affinity"
                  subtitle="Audience merchandise purchase breakdown"
                  isLoading={showLoading}
                  isEmpty={!hasAudience || !merchandiseData || merchandiseData.purchased_percentage == null}
                  emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudience}
                  hideWhenEmpty
                  hasAudience={hasAudience}
                >
                  {merchandiseData && (
                    <AffinityDonutChart
                      purchasedPercent={merchandiseData.purchased_percentage}
                      purchasedLabel="Purchased Merchandise"
                      color="#93C5FD"
                      buyers={formatBuyers(merchandiseData.buyers_count)}
                      avgOrder={formatCurrency(merchandiseData.avg_order_value)}
                    />
                  )}
                </DataCard>
              )}

              {hasFB && (
                <DataCard
                  title="Food & Beverage Affinity"
                  subtitle="Audience F&B purchase breakdown"
                  isLoading={showLoading}
                  isEmpty={!hasAudience || !fbData || fbData.purchased_percentage == null}
                  emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudience}
                  hideWhenEmpty
                  hasAudience={hasAudience}
                >
                  {fbData && (
                    <AffinityDonutChart
                      purchasedPercent={fbData.purchased_percentage}
                      purchasedLabel="Purchased F&B"
                      color="#86EFAC"
                      buyers={formatBuyers(fbData.buyers_count)}
                      avgOrder={formatCurrency(fbData.avg_order_value)}
                    />
                  )}
                </DataCard>
              )}
            </div>
          )}

          {showTripleRow && (
            <div className={cn("col-span-3 grid gap-5", tripleRowCols)}>
              {hasOverlap && (
                <AudienceOverlapCard
                  overlaps={audienceOverlaps}
                  isLoading={showLoading}
                  hasAudience={hasAudience}
                />
              )}

              {hasSports && (
                <SportsAffinityCard sports={sportsInterests} isLoading={showLoading} hasAudience={hasAudience} />
              )}

              {hasCrossSell && (
                <DataCard
                  title="Cross-Sell Likelihood"
                  subtitle="Exposure to cross-sell purchase categories"
                  isLoading={showLoading}
                  isEmpty={!hasAudience || crossSellCategories.length === 0}
                  emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudience}
                  hideWhenEmpty
                  hasAudience={hasAudience}
                >
                  <UpsellBarChart categories={crossSellCategories} />
                </DataCard>
              )}
            </div>
          )}

          <MessagingCard
            hasAudience={hasAudience}
            isLoading={isLoadingICP && hasAudience}
            icpData={icpData}
          />
        </>
      )}
    </div>
  );
}

interface AudienceTableCardProps {
  audiences: Array<{ name: string; purchases: number; revenue: number; description: string }>;
  isLoading: boolean;
  segment: string;
  selectedAudience?: string;
  onSelectAudience?: (name: string) => void;
  dateRange: DateRange | undefined;
  onDateRangeChange: (range: DateRange | undefined) => void;
}

function AudienceTableCard({
  audiences,
  isLoading,
  segment,
  selectedAudience,
  onSelectAudience,
  dateRange,
  onDateRangeChange,
}: AudienceTableCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [granularity, setGranularity] = useState<TrendsGranularity>("monthly");

  const sorted = useMemo(
    () =>
      [...audiences].sort((a, b) => {
        if (a.name === "Unknown") return 1;
        if (b.name === "Unknown") return -1;
        return b.revenue - a.revenue;
      }),
    [audiences],
  );

  const allRevenueZero = audiences.length > 0 && audiences.every((a) => a.revenue === 0);

  const personaNames = useMemo(
    () => sorted.map((a) => a.name),
    [sorted],
  );

  const hasAudience = !!selectedAudience;

  // Aggregate trends (used for summary + single-line mode when audience selected)
  const { data: trendsData, isLoading: isLoadingTrends } = useTrendsData(
    segment || null,
    dateRange?.from,
    dateRange?.to,
    granularity,
    selectedAudience || undefined,
  );

  // Per-persona trends (only when no audience selected and we have personas)
  const { data: perPersonaData, isLoading: isLoadingPerPersona } =
    usePerPersonaTrendsData(
      !hasAudience ? segment || null : null,
      dateRange?.from,
      dateRange?.to,
      granularity,
      !hasAudience ? personaNames : [],
    );

  // Build series config with matching audience colors
  const seriesConfig: SeriesConfig[] | undefined = useMemo(() => {
    if (!hasAudience) {
      if (personaNames.length === 0) return undefined;
      return sorted.map((a, i) => ({
        dataKey: a.name,
        name: a.name,
        color: getAudienceColor(a.name, i),
      }));
    }
    const idx = sorted.findIndex((a) => a.name === selectedAudience);
    if (idx === -1) return undefined;
    return [{
      dataKey: "total_revenue",
      name: selectedAudience,
      color: getAudienceColor(selectedAudience, idx),
    }];
  }, [hasAudience, personaNames, sorted, selectedAudience]);

  const singleLineData = useMemo(() => {
    if (!trendsData?.trends) return [];
    return trendsData.trends.map((period) => ({
      period: period.period,
      total_revenue: period.total_revenue,
    }));
  }, [trendsData]);

  const useMultiLine = !hasAudience && perPersonaData.length > 0;
  const chartData = useMultiLine ? perPersonaData : singleLineData;
  const chartIsLoading = hasAudience ? isLoadingTrends : isLoadingTrends || isLoadingPerPersona;
  const hasTrendsData = chartData.length > 0;

  return (
    <Collapsible open={isExpanded} onOpenChange={setIsExpanded} asChild>
      <Card className="col-span-3">
        <CardHeader>
          <CardTitle>{segment} Audiences</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <TableSkeleton rows={5} />
          ) : (
            <div className="flex items-stretch">
              <div className="flex-1 min-w-0">
                <AudienceTable
                  audiences={sorted}
                  selectedAudience={selectedAudience}
                  onSelectAudience={onSelectAudience}
                />
              </div>

              {!allRevenueZero && trendsData?.summary && (
                <>
                  <div className="w-px bg-border mx-4 my-3" />
                  <div className="w-[180px] shrink-0 flex flex-col justify-center gap-4 py-3">
                    <div>
                      <p className="text-[11px] uppercase tracking-wide text-muted-foreground mb-0.5">
                        Total Revenue
                      </p>
                      <p className="text-[22px] font-bold">
                        ${trendsData.summary.total_revenue.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 0 })}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] uppercase tracking-wide text-muted-foreground mb-0.5">
                        Total Purchases
                      </p>
                      <p className="text-[22px] font-bold">
                        {trendsData.summary.total_purchases.toLocaleString("en-US")}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] uppercase tracking-wide text-muted-foreground mb-0.5">
                        Avg per Purchase
                      </p>
                      <p className="text-[22px] font-bold">
                        ${trendsData.summary.avg_revenue_per_purchase.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </p>
                    </div>
                  </div>
                </>
              )}
            </div>
          )}
        </CardContent>

        {!allRevenueZero && (
          <>
            <CollapsibleTrigger asChild>
              <div className="border-t border-border flex items-center justify-center py-2 cursor-pointer hover:bg-muted/50 transition-colors">
                <ChevronDown
                  className={cn(
                    "h-5 w-5 text-muted-foreground transition-transform",
                    isExpanded && "rotate-180",
                  )}
                />
              </div>
            </CollapsibleTrigger>
            <CollapsibleContent className="data-[state=open]:animate-collapsible-down data-[state=closed]:animate-collapsible-up overflow-hidden">
              <CardContent>
                <div className="flex items-center justify-between mb-4">
                  <span className="text-sm font-semibold text-muted-foreground">Revenue Trends</span>
                  <div className="flex items-center gap-2">
                    <DateRangePicker dateRange={dateRange} onDateRangeChange={onDateRangeChange} />
                    <GranularityToggle value={granularity} onChange={setGranularity} />
                  </div>
                </div>
                {chartIsLoading ? (
                  <Skeleton className="h-[320px] w-full" />
                ) : hasTrendsData ? (
                  <RevenueLineChart
                    data={chartData}
                    granularity={granularity}
                    series={seriesConfig}
                  />
                ) : (
                  <p className="text-muted-foreground">
                    {EMPTY_STATE_MESSAGES.trendsNoData}
                  </p>
                )}
              </CardContent>
            </CollapsibleContent>
          </>
        )}
      </Card>
    </Collapsible>
  );
}

interface MessagingCardProps {
  hasAudience: boolean;
  isLoading: boolean;
  icpData: ICPData | undefined;
}

function MessagingCard({
  hasAudience,
  isLoading,
  icpData,
}: MessagingCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const messageFlow = transformMessageFlow(icpData);
  const purchaseMotivations = transformPurchaseMotivations(icpData);
  const likelyObjections = transformLikelyObjections(icpData);
  const messageFlowSummary = extractMessageFlowSummary(icpData);

  const hasData =
    messageFlow.length > 0 ||
    purchaseMotivations.length > 0 ||
    likelyObjections.length > 0;

  if (isLoading) {
    return (
      <Card className="col-span-3">
        <CardHeader>
          <CardTitle>Messaging Recommendation Details</CardTitle>
          <p className="text-sm text-muted-foreground">
            Insights derived from sales conversation analysis
          </p>
        </CardHeader>
        <CardContent>
          <TableSkeleton rows={5} />
        </CardContent>
      </Card>
    );
  }

  // Hide card when audience is selected but no messaging data available
  if (hasAudience && !hasData) {
    return null;
  }

  if (!hasAudience) {
    return (
      <Card className="col-span-3">
        <CardHeader>
          <CardTitle>Messaging Recommendation Details</CardTitle>
          <p className="text-sm text-muted-foreground">
            Insights derived from sales conversation analysis
          </p>
        </CardHeader>
        <CardContent>
          <p className="text-muted-foreground">
            {EMPTY_STATE_MESSAGES.selectAudienceMessaging}
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="col-span-3">
      <CardHeader
        className="cursor-pointer select-none"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center justify-between">
          <div>
            <CardTitle>Messaging Recommendation Details</CardTitle>
            <p className="text-sm text-muted-foreground">
              Insights derived from sales conversation analysis
            </p>
          </div>
          <ChevronDown
            className={`h-5 w-5 text-muted-foreground transition-transform ${isExpanded ? "rotate-180" : ""}`}
          />
        </div>
      </CardHeader>

      <CardContent>
        <div className="grid grid-cols-3 gap-4">
          <MessageFlowColumn
            data={messageFlow}
            summary={messageFlowSummary}
            isExpanded={isExpanded}
          />
          <PurchaseMotivationsColumn
            data={purchaseMotivations}
            limit={isExpanded ? undefined : 1}
          />
          <LikelyObjectionsColumn
            data={likelyObjections}
            limit={isExpanded ? undefined : 1}
          />
        </div>
      </CardContent>
    </Card>
  );
}

interface MessageFlowColumnProps {
  data: MessageFlowStep[];
  summary?: string | null;
  isExpanded?: boolean;
}

function MessageFlowColumn({
  data,
  summary,
  isExpanded,
}: MessageFlowColumnProps) {
  return (
    <div className="bg-muted rounded-md p-4">
      <div className="flex items-center gap-2 pb-3 mb-3 border-b border-border">
        <TrendingUp className="h-5 w-5 text-blue-500" />
        <span className="font-semibold">Message Flow</span>
      </div>
      <div className="space-y-3">
        {!isExpanded && summary ? (
          <>
            <p className="text-sm text-foreground">{summary}</p>
            <div className="text-muted-foreground text-center font-medium">
              ...
            </div>
          </>
        ) : (
          data.map((step, index) => (
            <div key={index} className="flex items-start gap-3">
              <div
                className="w-2.5 h-2.5 rounded-full mt-1.5 flex-shrink-0 bg-blue-500"
              />
              <div>
                <span className="font-medium text-blue-600">{step.title}</span>
                <br />
                <span className="text-muted-foreground text-sm">
                  {step.description}
                </span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

interface PurchaseMotivationsColumnProps {
  data: PurchaseMotivation[];
  limit?: number;
}

function PurchaseMotivationsColumn({
  data,
  limit,
}: PurchaseMotivationsColumnProps) {
  const displayData = limit ? data.slice(0, limit) : data;
  const hasMore = limit && data.length > limit;

  return (
    <div className="bg-muted rounded-md p-4">
      <div className="flex items-center gap-2 pb-3 mb-3 border-b border-border">
        <Layers className="h-5 w-5 text-green-500" />
        <span className="font-semibold">Purchase Motivations</span>
      </div>
      <div className="space-y-3">
        {displayData.map((motivation, index) => (
          <div key={index} className="flex items-start gap-3">
            <CheckCircle2 className="h-5 w-5 text-green-500 flex-shrink-0 mt-0.5" />
            <div>
              <span className="text-foreground">{motivation.text}</span>
              <br />
              <span className="text-xs bg-gray-200 text-gray-600 px-2 py-0.5 rounded">
                {motivation.conversationPercentage}% of conversations
              </span>
            </div>
          </div>
        ))}
        {hasMore && (
          <div className="text-muted-foreground text-center font-medium">
            ...
          </div>
        )}
      </div>
    </div>
  );
}

interface LikelyObjectionsColumnProps {
  data: LikelyObjection[];
  limit?: number;
}

function LikelyObjectionsColumn({ data, limit }: LikelyObjectionsColumnProps) {
  const displayData = limit ? data.slice(0, limit) : data;
  const hasMore = limit && data.length > limit;

  return (
    <div className="bg-muted rounded-md p-4">
      <div className="flex items-center gap-2 pb-3 mb-3 border-b border-border">
        <AlertCircle className="h-5 w-5 text-yellow-500" />
        <span className="font-semibold">Likely Objections</span>
      </div>
      <div className="space-y-3">
        {displayData.map((objection, index) => (
          <div key={index} className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-yellow-500 flex-shrink-0 mt-0.5" />
            <div>
              <span className="text-foreground">{objection.text}</span>
              <br />
              <span className="text-xs bg-gray-200 text-gray-600 px-2 py-0.5 rounded">
                {objection.conversationPercentage}% of conversations
              </span>
            </div>
          </div>
        ))}
        {hasMore && (
          <div className="text-muted-foreground text-center font-medium">
            ...
          </div>
        )}
      </div>
    </div>
  );
}

function GranularityToggle({
  value,
  onChange,
}: {
  value: TrendsGranularity;
  onChange: (v: TrendsGranularity) => void;
}) {
  const options: TrendsGranularity[] = ["daily", "weekly", "monthly"];
  return (
    <div className="inline-flex items-center h-9 rounded-md border bg-background shadow-xs dark:bg-input/30 dark:border-input">
      {options.map((opt) => (
        <button
          key={opt}
          onClick={() => onChange(opt)}
          className={cn(
            "px-3 h-full text-sm font-medium rounded-md capitalize transition-colors",
            value === opt
              ? "bg-accent text-foreground"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {opt}
        </button>
      ))}
    </div>
  );
}

function TrendsSummaryRow({
  totalRevenue,
  totalPurchases,
  avgPerPurchase,
}: {
  totalRevenue: number;
  totalPurchases: number;
  avgPerPurchase: number;
}) {
  return (
    <div className="grid grid-cols-3 gap-4 mb-4">
      <div className="bg-muted rounded-md p-3">
        <p className="text-xs text-muted-foreground">Total Revenue</p>
        <p className="text-lg font-semibold">
          ${totalRevenue.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 0 })}
        </p>
      </div>
      <div className="bg-muted rounded-md p-3">
        <p className="text-xs text-muted-foreground">Total Purchases</p>
        <p className="text-lg font-semibold">
          {totalPurchases.toLocaleString("en-US")}
        </p>
      </div>
      <div className="bg-muted rounded-md p-3">
        <p className="text-xs text-muted-foreground">Avg per Purchase</p>
        <p className="text-lg font-semibold">
          ${avgPerPurchase.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
        </p>
      </div>
    </div>
  );
}

interface TraitAnalysisCardProps {
  audiences: Array<{ name: string; revenue: number }>;
  segment: string;
  selectedAudience: string;
  onSelectAudience?: (name: string) => void;
}

function TraitAnalysisCard({
  audiences,
  segment,
  selectedAudience,
  onSelectAudience,
}: TraitAnalysisCardProps) {
  const selectedView = selectedAudience || "segment";
  const { isExpanded, toggle, cardRef } = useExpandableCard();
  const ExpandIcon = isExpanded ? Minimize2 : Maximize2;

  const handleViewChange = (value: string) => {
    onSelectAudience?.(value === "segment" ? "" : value);
  };

  const { data: segmentIcpData, isLoading: isLoadingSegment } =
    useSegmentICPData(segment || null);

  const { data: audienceIcpData, isLoading: isLoadingAudience } =
    useICPData(
      segment || null,
      selectedView !== "segment" ? selectedView : null,
    );

  const segmentTraits = useMemo(
    () => transformSegmentTraits(segmentIcpData),
    [segmentIcpData],
  );

  const audienceTraits = useMemo(
    () => transformTraits(audienceIcpData),
    [audienceIcpData],
  );

  const decisionMakerSignals = useMemo(
    () => transformDecisionMakerSignals(audienceIcpData),
    [audienceIcpData],
  );

  const segmentDecisionMakerTraits = useMemo(
    () => transformSegmentDecisionMakerTraits(segmentIcpData),
    [segmentIcpData],
  );

  const isSegmentView = selectedView === "segment";
  const isLoading = isSegmentView ? isLoadingSegment : isLoadingAudience;
  const currentDecisionMakerTraits = isSegmentView ? segmentDecisionMakerTraits : decisionMakerSignals;
  const hasData = isSegmentView ? segmentTraits.length > 0 : audienceTraits.length > 0;

  const sortedAudiences = useMemo(
    () =>
      [...audiences]
        .filter((a) => a.name !== "Unknown")
        .sort((a, b) => b.revenue - a.revenue),
    [audiences],
  );

  return (
    <Card ref={cardRef} className={cn("col-span-3 transition-all duration-300 ease-out", isExpanded && "h-[90vh]")} data-onboarding="audience-traits">
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>Detailed Trait Analysis</CardTitle>
          <div className="flex items-center gap-2">
            <Select value={selectedView} onValueChange={handleViewChange}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="segment">Segment</SelectItem>
                <SelectSeparator />
                {sortedAudiences.map((audience) => (
                  <SelectItem key={audience.name} value={audience.name}>
                    {audience.name}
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
        </div>
      </CardHeader>
      <CardContent className={cn(isExpanded && "flex-1 overflow-hidden")}>
        <div className={cn(!isExpanded && currentDecisionMakerTraits.length === 0 ? "h-[400px]" : "", isExpanded && "h-full overflow-y-auto custom-scrollbar")}>
          {isLoading ? (
            <TableSkeleton rows={5} />
          ) : hasData ? (
            <>
              {segment.toLowerCase() === "suites" && (
                <div className="flex items-center gap-2 mb-3">
                  <div className="w-1 h-5 rounded-full bg-blue-500" />
                  <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                    Business Traits / Signals
                  </h3>
                </div>
              )}
              {isSegmentView ? (
                <SegmentTraitsTable traits={segmentTraits} isExpanded={isExpanded} />
              ) : (
                <TraitsTable traits={audienceTraits} isExpanded={isExpanded} />
              )}
              {currentDecisionMakerTraits.length > 0 && (
                <>
                  <div className="border-t-2 border-dashed border-muted-foreground/30 relative mt-6">
                    <span className="absolute left-1/2 -translate-x-1/2 -translate-y-1/2 bg-card px-3 text-xs text-muted-foreground font-medium">
                      Decision Makers
                    </span>
                  </div>
                  <div className="mt-6">
                    <div className="flex items-center gap-2 mb-3">
                      <div className="w-1 h-5 rounded-full bg-green-500" />
                      <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                        Decision Maker Signals
                      </h3>
                    </div>
                    <TraitsTable traits={currentDecisionMakerTraits} isExpanded={isExpanded} />
                  </div>
                </>
              )}
            </>
          ) : (
            <p className="text-muted-foreground">
              No trait data available.
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}


interface SegmentTraitsTableProps {
  traits: TransformedSegmentTrait[];
  isExpanded?: boolean;
}

function SegmentTraitsTable({ traits, isExpanded }: SegmentTraitsTableProps) {
  const overRepresented = traits.filter((t) => !t.isUnderRepresented);
  const underRepresented = traits.filter((t) => t.isUnderRepresented);

  return (
    <div
      className="overflow-x-auto overflow-y-auto custom-scrollbar"
      style={{ maxHeight: isExpanded ? "calc(90vh - 120px)" : "400px" }}
    >
      <table className="w-full">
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
        <tbody>
          {overRepresented.map((trait, index) => (
            <tr key={`over-${trait.rank}`} className={cn("border-b", index === overRepresented.length - 1 && underRepresented.length > 0 && "border-0")}>
              <td className="py-3 pr-4 font-semibold">{trait.rank}</td>
              <td className="py-3 pr-4">
                <DomainBadge domain={trait.domain} />
              </td>
              <td className="py-3 pr-4">{trait.name}</td>
              <td className="py-3 pr-4">{trait.value}</td>
              <td className="py-3 pr-4 text-center">
                {trait.insight ? (
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Info className="h-4 w-4 text-muted-foreground inline-block cursor-help" />
                    </TooltipTrigger>
                    <TooltipContent
                      side="top"
                      showArrow={false}
                      className="max-w-xs bg-white/80 text-foreground border border-border/50 shadow-lg backdrop-blur-sm"
                    >
                      {trait.insight}
                    </TooltipContent>
                  </Tooltip>
                ) : (
                  <span className="text-muted-foreground text-xs">—</span>
                )}
              </td>
              <td className="py-3 text-right">
                <LiftBadge lift={trait.lift} />
              </td>
            </tr>
          ))}
          {underRepresented.length > 0 && (
            <tr>
              <td colSpan={6} className="py-3">
                <div className="border-t-2 border-dashed border-muted-foreground/30 relative">
                  <span className="absolute left-1/2 -translate-x-1/2 -translate-y-1/2 bg-card px-3 text-xs text-muted-foreground font-medium">
                    Negative Traits
                  </span>
                </div>
              </td>
            </tr>
          )}
          {underRepresented.map((trait) => (
            <tr key={`under-${trait.rank}`} className="border-b last:border-0">
              <td className="py-3 pr-4 font-semibold">{trait.rank}</td>
              <td className="py-3 pr-4">
                <DomainBadge domain={trait.domain} />
              </td>
              <td className="py-3 pr-4">{trait.name}</td>
              <td className="py-3 pr-4">{trait.value}</td>
              <td className="py-3 pr-4 text-center">
                {trait.insight ? (
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Info className="h-4 w-4 text-muted-foreground inline-block cursor-help" />
                    </TooltipTrigger>
                    <TooltipContent
                      side="top"
                      showArrow={false}
                      className="max-w-xs bg-white/80 text-foreground border border-border/50 shadow-lg backdrop-blur-sm"
                    >
                      {trait.insight}
                    </TooltipContent>
                  </Tooltip>
                ) : (
                  <span className="text-muted-foreground text-xs">—</span>
                )}
              </td>
              <td className="py-3 text-right">
                <LiftBadge lift={trait.lift} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface SportsAffinityCardProps {
  sports: InterestWithPercent[];
  isLoading: boolean;
  hasAudience: boolean;
}

function SportsAffinityCard({ sports, isLoading, hasAudience }: SportsAffinityCardProps) {
  const chartData = sports.map((sport) => ({
    name: sport.name,
    percentage: parseFloat(sport.percentage) || 0,
  }));

  return (
    <DataCard
      title="Sports Affinity"
      isLoading={isLoading}
      isEmpty={sports.length === 0}
      emptyMessage={hasAudience ? EMPTY_STATE_MESSAGES.dataNotAvailable : EMPTY_STATE_MESSAGES.selectAudienceInterests}
      hideWhenEmpty
      hasAudience={hasAudience}
    >
      <UpsellBarChart categories={chartData} color="blue" maxHeight="240px" />
    </DataCard>
  );
}

interface TraitsTableProps {
  traits: ReturnType<typeof transformTraits>;
  isExpanded?: boolean;
}

function TraitsTable({ traits, isExpanded }: TraitsTableProps) {
  return (
    <div
      className="overflow-x-auto overflow-y-auto custom-scrollbar"
      style={{ maxHeight: isExpanded ? "calc(90vh - 120px)" : "400px" }}
    >
      <table className="w-full">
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
        <tbody>
          {traits.map((trait) => (
            <tr key={trait.rank} className="border-b last:border-0">
              <td className="py-3 pr-4 font-semibold">{trait.rank}</td>
              <td className="py-3 pr-4">
                <DomainBadge domain={trait.domain} />
              </td>
              <td className="py-3 pr-4">{trait.name}</td>
              <td className="py-3 pr-4">{trait.value}</td>
              <td className="py-3 pr-4 text-center">
                {trait.insight ? (
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Info className="h-4 w-4 text-muted-foreground inline-block cursor-help" />
                    </TooltipTrigger>
                    <TooltipContent
                      side="top"
                      showArrow={false}
                      className="max-w-xs bg-white/80 text-foreground border border-border/50 shadow-lg backdrop-blur-sm"
                    >
                      {trait.insight}
                    </TooltipContent>
                  </Tooltip>
                ) : (
                  <span className="text-muted-foreground text-xs">—</span>
                )}
              </td>
              <td className="py-3 text-right">
                <LiftBadge lift={trait.lift} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
