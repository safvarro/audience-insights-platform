"use client";

import { Button } from "@/components/ui/button";
import { getLeadSourceStyle } from "@/lib/lead-source";
import type { ProspectData } from "@/types/api";
import type { CustomCellRendererProps } from "ag-grid-react";
import { Eye } from "lucide-react";
import type { LeadScoringGridContext } from "../lead-scoring-grid";

export function NameCellRenderer(props: CustomCellRendererProps<ProspectData, string, LeadScoringGridContext>) {
  const { data, context } = props;
  const onViewDetails = context?.onViewDetails;
  if (!data) return null;

  const isBusiness = data.entity_type === "business";
  const fullName = isBusiness
    ? data.company_name || "Unknown Company"
    : `${data.first_name ?? ""} ${data.last_name ?? ""}`.trim();
  const initials = isBusiness
    ? (data.company_name?.[0] ?? "B").toUpperCase()
    : `${data.first_name?.[0] ?? ""}${data.last_name?.[0] ?? ""}`.toUpperCase();
  const sourceStyle = getLeadSourceStyle(data.lead_source);

  return (
    <div className="relative flex items-center gap-3 w-full h-full">
      <div className={`shrink-0 w-9 h-9 rounded-full ${sourceStyle.avatarBg} ${sourceStyle.avatarText} flex items-center justify-center text-sm font-medium`}>
        {initials}
      </div>
      <div className="min-w-0 flex-1">
        <p className="font-medium text-sm text-zinc-900 truncate">{fullName}</p>
      </div>
      <Button
        variant="ghost"
        size="sm"
        onClick={(e) => {
          e.stopPropagation();
          onViewDetails?.(data);
        }}
        className="view-details-btn absolute right-0 top-1/2 -translate-y-1/2 h-7 px-2 opacity-0 transition-opacity bg-zinc-100 text-zinc-500 hover:text-indigo-600 hover:bg-indigo-50 cursor-pointer"
      >
        <Eye className="h-4 w-4 mr-1" />
        View
      </Button>
    </div>
  );
}
