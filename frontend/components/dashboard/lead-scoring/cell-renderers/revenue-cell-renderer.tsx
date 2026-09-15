"use client";

import type { CustomCellRendererProps } from "ag-grid-react";
import type { ProspectData } from "@/types/api";

function getRevenueBadgeStyle(revenue: string): { bg: string; text: string } {
  const lower = revenue.toLowerCase();
  if (lower.includes("100m") || lower.includes("1b") || lower.includes("500m") || lower.includes("50m")) {
    return { bg: "bg-green-100", text: "text-green-700" };
  }
  if (lower.includes("10m") || lower.includes("5m")) {
    return { bg: "bg-yellow-100", text: "text-yellow-700" };
  }
  return { bg: "bg-gray-100", text: "text-gray-600" };
}

export function RevenueCellRenderer(props: CustomCellRendererProps<ProspectData>) {
  const { value } = props;
  if (!value) {
    return (
      <div className="flex items-center h-full">
        <span className="text-zinc-400">—</span>
      </div>
    );
  }

  const formatted = String(value).replace(/_/g, " ");
  const style = getRevenueBadgeStyle(formatted);

  return (
    <div className="flex items-center h-full">
      <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${style.bg} ${style.text}`}>
        {formatted}
      </span>
    </div>
  );
}
