"use client";

import type { CustomCellRendererProps } from "ag-grid-react";
import type { ProspectData } from "@/types/api";
import { ExternalLink } from "lucide-react";

export function WebsiteCellRenderer(props: CustomCellRendererProps<ProspectData>) {
  const { value } = props;
  if (!value) {
    return (
      <div className="flex items-center h-full">
        <span className="text-zinc-400">—</span>
      </div>
    );
  }

  const url = String(value);
  const href = url.startsWith("http") ? url : `https://${url}`;

  return (
    <div className="flex items-center h-full">
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-1 text-sm text-indigo-600 hover:text-indigo-800 hover:underline transition-colors truncate"
        onClick={(e) => e.stopPropagation()}
      >
        <span className="truncate">{url}</span>
        <ExternalLink className="h-3 w-3 flex-shrink-0" />
      </a>
    </div>
  );
}
