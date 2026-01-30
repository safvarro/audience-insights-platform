"use client";

import { DomainBadge, LiftBadge } from "@/components/ui/domain-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { transformB2BTraits } from "@/lib/transformers/b2b";
import type { TransformedTrait } from "@/lib/transformers/traits";
import type { B2BData } from "@/types/b2b";
import { Info } from "lucide-react";
import { useMemo } from "react";

interface B2BTraitsSectionProps {
  b2bData: B2BData | undefined;
  isLoading: boolean;
  hasAudience: boolean;
}

export function B2BTraitsSection({
  b2bData,
  isLoading,
  hasAudience,
}: B2BTraitsSectionProps) {
  const businessTraits = useMemo(
    () => (b2bData?.traits.business_traits ? transformB2BTraits(b2bData.traits.business_traits) : []),
    [b2bData?.traits.business_traits],
  );

  const decisionMakerTraits = useMemo(
    () =>
      b2bData?.traits.decision_maker_traits
        ? transformB2BTraits(b2bData.traits.decision_maker_traits)
        : [],
    [b2bData?.traits.decision_maker_traits],
  );

  if (!hasAudience) {
    return null;
  }

  if (!isLoading && businessTraits.length === 0 && decisionMakerTraits.length === 0) {
    return null;
  }

  return (
    <>
      <h2 className="text-2xl font-semibold">B2B Traits</h2>
      <Card>
        <CardHeader>
          <CardTitle>Combined Trait Analysis</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : (
            <div className="space-y-6">
              {/* Business Traits */}
              {businessTraits.length > 0 && (
                <div>
                  <div className="flex items-center gap-2 mb-3">
                    <div className="w-1 h-5 rounded-full bg-blue-500" />
                    <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                      Business Traits / Signals
                    </h3>
                  </div>
                  <TraitsTable traits={businessTraits} />
                </div>
              )}

              {/* Divider */}
              {businessTraits.length > 0 && decisionMakerTraits.length > 0 && (
                <div className="border-t-2 border-dashed border-muted-foreground/30 relative">
                  <span className="absolute left-1/2 -translate-x-1/2 -translate-y-1/2 bg-card px-3 text-xs text-muted-foreground font-medium">
                    Decision Makers
                  </span>
                </div>
              )}

              {/* Decision Maker Traits */}
              {decisionMakerTraits.length > 0 && (
                <div>
                  <div className="flex items-center gap-2 mb-3">
                    <div className="w-1 h-5 rounded-full bg-green-500" />
                    <h3 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                      Decision Maker Traits
                    </h3>
                  </div>
                  <TraitsTable traits={decisionMakerTraits} />
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </>
  );
}

interface TraitsTableProps {
  traits: TransformedTrait[];
}

function TraitsTable({ traits }: TraitsTableProps) {
  return (
    <div
      className="overflow-x-auto overflow-y-auto custom-scrollbar"
      style={{ maxHeight: "250px" }}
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
