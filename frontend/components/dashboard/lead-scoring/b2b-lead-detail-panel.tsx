"use client";

import { Button } from "@/components/ui/button";
import { getLeadSourceStyle } from "@/lib/lead-source";
import type { ProspectData } from "@/types/api";
import { X } from "lucide-react";
import { B2BLeadDetailContent } from "./b2b-lead-detail-content";

interface B2BLeadDetailPanelProps {
  prospect: ProspectData | null;
  onClose: () => void;
  isSalesforceConnected?: boolean;
}

export function B2BLeadDetailPanel({ prospect, onClose, isSalesforceConnected }: B2BLeadDetailPanelProps) {
  if (!prospect) return null;

  const companyName = prospect.company_name || "Unknown Company";
  const initial = companyName[0]?.toUpperCase() ?? "B";
  const sourceStyle = getLeadSourceStyle(prospect.lead_source);
  const industryName =
    (prospect.industry as Record<string, unknown> | null)?.industry_name as string | undefined ??
    (prospect.industry as Record<string, unknown> | null)?.industry_primary as string | undefined;

  return (
    <div className="w-[380px] 2xl:w-[440px] h-full flex-shrink-0 border rounded-md bg-white overflow-y-auto animate-in slide-in-from-right duration-300">
      {/* Sticky Header */}
      <div className="sticky top-0 z-10 bg-white border-b px-4 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3 min-w-0">
            <div className={`flex-shrink-0 w-10 h-10 rounded-lg ${sourceStyle.avatarBg} ${sourceStyle.avatarText} flex items-center justify-center text-sm font-semibold`}>
              {initial}
            </div>
            <div className="min-w-0 flex-1">
              <h2 className="text-lg font-semibold truncate">
                {companyName}
              </h2>
              {industryName && (
                <p className="text-sm text-muted-foreground truncate">{industryName}</p>
              )}
              <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${sourceStyle.badgeBg} ${sourceStyle.badgeText}`}>
                {sourceStyle.label}
              </span>
            </div>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={onClose}
            className="flex-shrink-0"
          >
            <X className="h-4 w-4" />
            <span className="sr-only">Close panel</span>
          </Button>
        </div>
      </div>

      {/* Content */}
      <div className="p-4">
        <B2BLeadDetailContent prospect={prospect} isSalesforceConnected={isSalesforceConnected} />
      </div>
    </div>
  );
}
