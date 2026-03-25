"use client";

import type { CustomCellRendererProps } from "ag-grid-react";
import type { ProspectData } from "@/types/api";

export function HiringCellRenderer(props: CustomCellRendererProps<ProspectData>) {
  const { value } = props;
  if (value === undefined || value === null) {
    return (
      <div className="flex items-center h-full">
        <span className="text-zinc-400">—</span>
      </div>
    );
  }

  const isHiring = String(value) === "true" || value === true;

  return (
    <div className="flex items-center justify-center h-full">
      <span
        className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
          isHiring ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"
        }`}
      >
        <span className={`mr-1 inline-block w-1.5 h-1.5 rounded-full ${isHiring ? "bg-green-500" : "bg-red-500"}`} />
        {isHiring ? "Yes" : "No"}
      </span>
    </div>
  );
}
