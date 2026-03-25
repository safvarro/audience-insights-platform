// components/dashboard/lead-scoring/b2b-lead-detail-content.tsx
"use client";

import { CATEGORY_COLORS, DEFAULT_CATEGORY_COLOR, PERSONA_COLOR } from "@/constants/colors";
import { cn } from "@/lib/utils";
import type { ProspectData } from "@/types/api";
import { ChevronDown, ExternalLink, Globe, Lightbulb } from "lucide-react";
import { useState } from "react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  ContactActions,
  ContactDetails,
  getScoreExplanation,
} from "./shared-detail-components";
import { PushToSalesforceDialog } from "./push-to-salesforce-dialog";

interface B2BLeadDetailContentProps {
  prospect: ProspectData;
  isSalesforceConnected?: boolean;
}

// --- Helpers to extract data from enrichment blobs ---

function extractField<T = string>(
  blob: Record<string, unknown> | null | undefined,
  ...keys: string[]
): T | undefined {
  if (!blob) return undefined;
  for (const key of keys) {
    if (blob[key] !== undefined && blob[key] !== null) return blob[key] as T;
  }
  return undefined;
}

function formatBucket(val: string): string {
  return val.replace(/_/g, " ");
}

// --- Sub-sections ---

function CompanyOverview({ prospect }: { prospect: ProspectData }) {
  const industryName = extractField(prospect.industry, "industry_name", "industry_primary");
  const revenueRange = extractField(prospect.funding, "revenue_range");
  const fundingStage = extractField(prospect.funding, "funding_stage");
  const hiringActive = extractField<string | boolean>(prospect.hiring, "hiring_active");

  const cards: { label: string; value: string; color?: string }[] = [];
  if (industryName) cards.push({ label: "Industry", value: industryName });
  if (revenueRange) cards.push({ label: "Revenue", value: formatBucket(revenueRange), color: "text-green-700" });
  if (fundingStage) cards.push({ label: "Funding Stage", value: formatBucket(fundingStage) });
  if (hiringActive !== undefined) {
    const isActive = hiringActive === "true" || hiringActive === true;
    cards.push({
      label: "Hiring",
      value: isActive ? "● Active" : "Not Hiring",
      color: isActive ? "text-green-700" : "text-muted-foreground",
    });
  }

  if (cards.length === 0) return null;

  return (
    <div>
      <div className="flex items-center gap-2 mb-3">
        <Globe className="h-4 w-4 text-blue-400" />
        <p className="text-sm font-medium">Company Overview</p>
      </div>
      <div className="grid grid-cols-2 gap-3">
        {cards.map((card) => (
          <div key={card.label} className="bg-muted/50 rounded-lg p-3">
            <p className="text-[11px] text-muted-foreground mb-0.5">{card.label}</p>
            <p className={cn("text-sm font-semibold", card.color)}>{card.value}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function DigitalPresence({ prospect }: { prospect: ProspectData }) {
  const website = prospect.website;
  const linkedinUrl = extractField(prospect.social, "linkedin_url");

  const rows: { label: string; value: React.ReactNode }[] = [];

  if (website) {
    const href = website.startsWith("http") ? website : `https://${website}`;
    rows.push({
      label: "Website",
      value: (
        <a href={href} target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline inline-flex items-center gap-1 text-sm">
          {website} <ExternalLink className="h-3 w-3" />
        </a>
      ),
    });
  }

  if (linkedinUrl) {
    rows.push({
      label: "LinkedIn",
      value: (
        <a href={String(linkedinUrl)} target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline inline-flex items-center gap-1 text-sm">
          Company Profile <ExternalLink className="h-3 w-3" />
        </a>
      ),
    });
  }

  if (rows.length === 0) return null;

  return (
    <div>
      <div className="flex items-center gap-2 mb-3">
        <Globe className="h-4 w-4 text-green-400" />
        <p className="text-sm font-medium">Digital Presence</p>
      </div>
      <div className="p-3 bg-background rounded-md border">
        {rows.map((row, i) => (
          <div
            key={row.label}
            className={cn(
              "flex items-center justify-between text-sm py-1.5",
              i < rows.length - 1 && "border-b border-gray-100",
            )}
          >
            <span className="text-muted-foreground">{row.label}</span>
            <span className="text-right ml-3">{row.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function TechStackSection({ prospect }: { prospect: ProspectData }) {
  const techstack = prospect.techstack as Record<string, unknown> | null;
  if (!techstack || Object.keys(techstack).length === 0) return null;

  return (
    <div>
      <div className="flex items-center gap-2 mb-3">
        <Globe className="h-4 w-4 text-purple-400" />
        <p className="text-sm font-medium">Tech Stack</p>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {Object.keys(techstack).map((tech) => (
          <span
            key={tech}
            className="inline-flex items-center rounded-md bg-muted px-2.5 py-1 text-xs font-medium text-muted-foreground"
          >
            {tech}
          </span>
        ))}
      </div>
    </div>
  );
}

// --- Main B2B Detail Content ---

export function B2BLeadDetailContent({ prospect, isSalesforceConnected }: B2BLeadDetailContentProps) {
  const [isScoreOpen, setIsScoreOpen] = useState(false);
  const [salesforceOpen, setSalesforceOpen] = useState(false);
  const [isSummaryOpen, setIsSummaryOpen] = useState(false);

  const categoryColors = CATEGORY_COLORS[prospect.category] || DEFAULT_CATEGORY_COLOR;
  const safeScore = prospect.best_segment_score ?? 0;
  const scoreExplanation = getScoreExplanation(safeScore, prospect.category);

  return (
    <div className="space-y-4 xl:space-y-5">
      {/* 1. Contact Actions */}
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

      {/* 2. Contact Details */}
      <ContactDetails prospect={prospect} />

      {/* 3. Score + Audience + Why This Score */}
      <div>
        <p className="text-sm text-muted-foreground mb-2">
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

        <Collapsible open={isScoreOpen} onOpenChange={setIsScoreOpen}>
          <CollapsibleTrigger className="w-full">
            <div className="flex items-center justify-between p-4 bg-background rounded-md hover:bg-background/80 transition-colors cursor-pointer">
              <div>
                <p className="text-sm text-muted-foreground text-left">Lead Score</p>
                <div className="text-2xl font-bold text-left">{safeScore.toFixed(2)}</div>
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
                <p className="text-sm font-semibold text-gray-700">Why This Score?</p>
              </div>
              <ul className="space-y-1.5 mb-3">
                {scoreExplanation.factors.map((factor, index) => (
                  <li key={index} className="text-sm text-gray-600 flex items-start gap-2">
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
      </div>

      {/* 4. Company Overview */}
      <CompanyOverview prospect={prospect} />

      {/* 5. Digital Presence */}
      <DigitalPresence prospect={prospect} />

      {/* 6. Tech Stack */}
      <TechStackSection prospect={prospect} />

      {/* 7. Audience Summary */}
      {(() => {
        const summaryText = prospect.description?.replace(/Audience/gi, "Audience AI") ?? "";
        if (!summaryText) return null;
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
    </div>
  );
}
