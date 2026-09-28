"use client";

import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { getLeadSourceStyle } from "@/lib/lead-source";
import type { ProspectData } from "@/types/api";
import { LeadDetailContent } from "./lead-detail-content";

interface LeadDetailSheetProps {
  prospect: ProspectData | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  isSalesforceConnected?: boolean;
}

export function LeadDetailSheet({
  prospect,
  open,
  onOpenChange,
  isSalesforceConnected,
}: LeadDetailSheetProps) {
  if (!prospect) return null;

  const jobTitleWithCompany = prospect.company_name
    ? `${prospect.title} at ${prospect.company_name}`
    : prospect.title;

  const initials =
    `${prospect.first_name?.[0] ?? ""}${prospect.last_name?.[0] ?? ""}`.toUpperCase();
  const sourceStyle = getLeadSourceStyle(prospect.lead_source);

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="sm:max-w-lg overflow-y-auto pt-5">
        {/* Header with Avatar */}
        <SheetHeader>
          <div className="flex items-center gap-4">
            <div className={`flex-shrink-0 w-12 h-12 rounded-full ${sourceStyle.avatarBg} ${sourceStyle.avatarText} flex items-center justify-center text-lg font-medium`}>
              {initials}
            </div>
            <div className="min-w-0 flex-1">
              <SheetTitle className="text-xl">
                {prospect.first_name} {prospect.last_name}
              </SheetTitle>
              <SheetDescription>{jobTitleWithCompany}</SheetDescription>
              <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${sourceStyle.badgeBg} ${sourceStyle.badgeText}`}>
                {sourceStyle.label}
              </span>
            </div>
          </div>
        </SheetHeader>

        {/* Content */}
        <div className="px-4 pb-6">
          <LeadDetailContent prospect={prospect} isSalesforceConnected={isSalesforceConnected} />
        </div>
      </SheetContent>
    </Sheet>
  );
}
