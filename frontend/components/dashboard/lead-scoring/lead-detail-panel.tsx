"use client";

import { Button } from "@/components/ui/button";
import { getLeadSourceStyle } from "@/lib/lead-source";
import type { ProspectData } from "@/types/api";
import { X } from "lucide-react";
import { LeadDetailContent } from "./lead-detail-content";

interface LeadDetailPanelProps {
  prospect: ProspectData | null;
  onClose: () => void;
  isSalesforceConnected?: boolean;
}

export function LeadDetailPanel({ prospect, onClose, isSalesforceConnected }: LeadDetailPanelProps) {
  if (!prospect) return null;

  const jobTitleWithCompany = prospect.company_name
    ? `${prospect.title} at ${prospect.company_name}`
    : prospect.title;

  const initials =
    `${prospect.first_name?.[0] ?? ""}${prospect.last_name?.[0] ?? ""}`.toUpperCase();
  const sourceStyle = getLeadSourceStyle(prospect.lead_source);

  return (
    <div className="w-[380px] 2xl:w-[440px] h-full flex-shrink-0 border rounded-md bg-white overflow-y-auto animate-in slide-in-from-right duration-300">
      {/* Sticky Header */}
      <div className="sticky top-0 z-10 bg-white border-b px-4 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3 min-w-0">
            <div className={`flex-shrink-0 w-10 h-10 rounded-full ${sourceStyle.avatarBg} ${sourceStyle.avatarText} flex items-center justify-center text-sm font-medium`}>
              {initials}
            </div>
            <div className="min-w-0 flex-1">
              <h2 className="text-lg font-semibold truncate">
                {prospect.first_name} {prospect.last_name}
              </h2>
              <p className="text-sm text-muted-foreground truncate">
                {jobTitleWithCompany}
              </p>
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
        <LeadDetailContent prospect={prospect} isSalesforceConnected={isSalesforceConnected} />
      </div>
    </div>
  );
}
