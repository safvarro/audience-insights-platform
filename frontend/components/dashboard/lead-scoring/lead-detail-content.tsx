"use client";

import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { CATEGORY_COLORS, DEFAULT_CATEGORY_COLOR, PERSONA_COLOR } from "@/constants/colors";
import { EMPTY_STATE_MESSAGES } from "@/constants/messages";
import {
  cn,
} from "@/lib/utils";
import type { ProspectData } from "@/types/api";
import {
  ChevronDown,
  ExternalLink,
  Globe,
  Lightbulb,
  MessageSquare,
} from "lucide-react";
import { useState } from "react";
import { PushToSalesforceDialog } from "./push-to-salesforce-dialog";
import { ContactActions, ContactDetails, getScoreExplanation } from "./shared-detail-components";

interface LeadDetailContentProps {
  prospect: ProspectData;
  isSalesforceConnected?: boolean;
}


function CompanyIntelligence({ prospect }: { prospect: ProspectData }) {
  const website = prospect.website;
  const industryName =
    (prospect.industry as Record<string, unknown> | null)?.industry_name as string | undefined ??
    (prospect.industry as Record<string, unknown> | null)?.industry_primary as string | undefined;
  const revenueRange = (prospect.funding as Record<string, unknown> | null)?.revenue_range as string | undefined;
  const fundingStage = (prospect.funding as Record<string, unknown> | null)?.funding_stage as string | undefined;
  const hiringActive = (prospect.hiring as Record<string, unknown> | null)?.hiring_active as string | undefined;
  const techstack = prospect.techstack as Record<string, unknown> | null;
  const linkedinUrl = (prospect.social as Record<string, unknown> | null)?.linkedin_url as string | undefined;

  const formatBucket = (val: string) => val.replace(/_/g, " ");

  const rows: { label: string; value: React.ReactNode }[] = [];

  if (website) {
    rows.push({
      label: "Website",
      value: (
        <a href={`https://${website}`} target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline inline-flex items-center gap-1">
          {website} <ExternalLink className="h-3 w-3" />
        </a>
      ),
    });
  }
  if (industryName) rows.push({ label: "Industry", value: industryName });
  if (revenueRange) rows.push({ label: "Revenue", value: formatBucket(revenueRange) });
  if (fundingStage) rows.push({ label: "Funding Stage", value: formatBucket(fundingStage) });
  if (hiringActive) rows.push({ label: "Hiring", value: hiringActive === "true" ? "Yes" : "No" });
  if (techstack && Object.keys(techstack).length > 0) {
    rows.push({
      label: "Tech Stack",
      value: (
        <div className="flex flex-wrap gap-1">
          {Object.keys(techstack).map((cat) => (
            <span key={cat} className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-700">
              {cat}
            </span>
          ))}
        </div>
      ),
    });
  }
  if (linkedinUrl) {
    rows.push({
      label: "LinkedIn",
      value: (
        <a href={linkedinUrl} target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline inline-flex items-center gap-1">
          Profile <ExternalLink className="h-3 w-3" />
        </a>
      ),
    });
  }

  if (rows.length === 0) return null;

  return (
    <div>
      <div className="flex items-center gap-2 mb-2">
        <Globe className="h-4 w-4 text-blue-400" />
        <p className="text-sm font-medium">Company Intelligence</p>
      </div>
      <div className="p-3 bg-background rounded-md border space-y-2">
        {rows.map((row, i) => (
          <div key={i} className="flex items-start justify-between text-sm py-1 border-b border-gray-100 last:border-0">
            <span className="text-muted-foreground">{row.label}</span>
            <span className="text-right text-gray-700 ml-3">{row.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function LeadDetailContent({ prospect, isSalesforceConnected }: LeadDetailContentProps) {
  const [isScoreOpen, setIsScoreOpen] = useState(false);
  const [salesforceOpen, setSalesforceOpen] = useState(false);
  const [isSummaryOpen, setIsSummaryOpen] = useState(false);

  const categoryColors =
    CATEGORY_COLORS[prospect.category] || DEFAULT_CATEGORY_COLOR;
  const safeScore = prospect.best_segment_score ?? 0;
  const scoreExplanation = getScoreExplanation(
    safeScore,
    prospect.category,
  );

  return (
    <div className="space-y-4 xl:space-y-5">
      {/* Contact Actions */}
      <ContactActions
        prospect={prospect}
        isSalesforceConnected={isSalesforceConnected}
        onPushToSalesforce={() => setSalesforceOpen(true)}
      />
      <PushToSalesforceDialog
        prospectIds={[prospect.id]}
        open={salesforceOpen}
        onOpenChange={setSalesforceOpen}
      />

      {/* Contact Details */}
      <ContactDetails prospect={prospect} />

      {/* Audience */}
      <div>
        <p className="text-sm text-muted-foreground">
          Audience:{" "}
          <span
            className={cn(
              "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium",
              categoryColors.bg,
              categoryColors.text,
              categoryColors.border,
            )}
          >
            {prospect.category}
          </span>
          {prospect.persona && (
            <>
              {" "}
              <span
                className={cn(
                  "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium",
                  PERSONA_COLOR.bg,
                  PERSONA_COLOR.text,
                  PERSONA_COLOR.border,
                )}
              >
                {prospect.persona}
              </span>
            </>
          )}
        </p>
      </div>

      {/* Profile Summary */}
      {(() => {
        const summaryText = prospect.description?.replace(/Audience/gi, "Audience AI") ?? "";
        const LIMIT = 180;
        const isLong = summaryText.length > LIMIT;
        const displayText = !isSummaryOpen && isLong ? summaryText.slice(0, LIMIT).trimEnd() : summaryText;
        return (
          <div className="cursor-pointer" onClick={() => setIsSummaryOpen(!isSummaryOpen)}>
            <p className="text-sm text-muted-foreground mb-2">Audience Summary</p>
            <p className="text-sm leading-relaxed">
              {displayText}
              {!isSummaryOpen && isLong && (
                <span className="text-muted-foreground">{"... "}
                  <span className="hover:underline underline-offset-2">Show more</span>
                </span>
              )}
              {isSummaryOpen && isLong && (
                <span className="text-muted-foreground">{" "}
                  <span className="underline-offset-2 hover:underline">Show less</span>
                </span>
              )}
            </p>
          </div>
        );
      })()}

      {/* Lead Score Dropdown */}
      <Collapsible open={isScoreOpen} onOpenChange={setIsScoreOpen}>
        <CollapsibleTrigger className="w-full">
          <div className="flex items-center justify-between p-4 bg-background rounded-md hover:bg-background/80 transition-colors cursor-pointer">
            <div>
              <p className="text-sm text-muted-foreground text-left">
                Lead Score
              </p>
              <div className="text-2xl font-bold text-left">
                {safeScore.toFixed(2)}
              </div>
            </div>
            <div className="flex items-center gap-1.5">
              {!isScoreOpen && (
                <span className="text-xs text-muted-foreground">Why this score</span>
              )}
              <ChevronDown
                className={cn(
                  "h-5 w-5 text-muted-foreground transition-transform",
                  isScoreOpen && "rotate-180",
                )}
              />
            </div>
          </div>
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="p-4 bg-background rounded-md border mt-2">
            <div className="flex items-center gap-2 mb-3">
              <Lightbulb className="h-4 w-4 text-gray-400" />
              <p className="text-sm font-semibold text-gray-700">
                Why This Score?
              </p>
            </div>
            <ul className="space-y-1.5 mb-3">
              {scoreExplanation.factors.map((factor, index) => (
                <li
                  key={index}
                  className="text-sm text-gray-600 flex items-start gap-2"
                >
                  <span className="text-gray-400 mt-1">•</span>
                  {factor}
                </li>
              ))}
            </ul>
            <p className="text-sm text-gray-700 font-medium border-t pt-2">
              {scoreExplanation.summary}
            </p>
          </div>
        </CollapsibleContent>
      </Collapsible>

      {prospect.entity_type === "business" ? (
        <CompanyIntelligence prospect={prospect} />
      ) : (
        <>
          {/* Recommended Approach (message_flow steps) */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <MessageSquare className="h-4 w-4 text-green-400" />
              <p className="text-sm font-medium">Recommended Approach</p>
            </div>
            <div className="p-3 bg-background rounded-md border">
              {Array.isArray(prospect.messaging_flow?.message_flow) &&
              prospect.messaging_flow.message_flow.length > 0 ? (
                <ol className="space-y-2">
                  {prospect.messaging_flow.message_flow.map((step, i) => (
                    <li key={i} className="text-sm text-gray-600 flex items-start gap-2">
                      <span className="flex-shrink-0 w-5 h-5 rounded-full bg-green-100 text-green-700 text-xs font-medium flex items-center justify-center mt-0.5">
                        {i + 1}
                      </span>
                      <div>
                        <span className="font-medium text-gray-700">{step.stage}</span>
                        <p className="mt-0.5 text-gray-600">{step.description}</p>
                      </div>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="text-sm text-muted-foreground italic">
                  {EMPTY_STATE_MESSAGES.leadScoringApproach}
                </p>
              )}
            </div>
          </div>

          {/* Recommended Messaging (purchase_motivations) */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <MessageSquare className="h-4 w-4 text-green-400" />
              <p className="text-sm font-medium">Recommended Messaging</p>
            </div>
            <div className="p-3 bg-background rounded-md border">
              {Array.isArray(prospect.messaging_flow?.purchase_motivations) &&
              prospect.messaging_flow.purchase_motivations.length > 0 ? (
                <ul className="space-y-2">
                  {prospect.messaging_flow.purchase_motivations.map((m, i) => (
                    <li key={i} className="flex items-center justify-between text-sm py-1.5 border-b border-gray-100 last:border-0">
                      <span className="text-gray-700">{m.motivation}</span>
                      <span className="flex-shrink-0 ml-3 rounded-full bg-green-50 text-green-700 px-2.5 py-0.5 text-xs font-semibold">
                        {m.percentage}%
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted-foreground italic">
                  {EMPTY_STATE_MESSAGES.leadScoringMessaging}
                </p>
              )}
            </div>
          </div>

          {/* Likely Objections */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <MessageSquare className="h-4 w-4 text-orange-400" />
              <p className="text-sm font-medium">Likely Objections</p>
            </div>
            <div className="p-3 bg-background rounded-md border">
              {Array.isArray(prospect.messaging_flow?.likely_objections) &&
              prospect.messaging_flow.likely_objections.length > 0 ? (
                <ul className="space-y-2">
                  {prospect.messaging_flow.likely_objections.map((o, i) => (
                    <li key={i} className="flex items-center justify-between text-sm py-1.5 border-b border-gray-100 last:border-0">
                      <span className="text-gray-700">{o.objection}</span>
                      <span className="flex-shrink-0 ml-3 rounded-full bg-orange-50 text-orange-700 px-2.5 py-0.5 text-xs font-semibold">
                        {o.percentage}%
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted-foreground italic">
                  {EMPTY_STATE_MESSAGES.leadScoringObjections}
                </p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
