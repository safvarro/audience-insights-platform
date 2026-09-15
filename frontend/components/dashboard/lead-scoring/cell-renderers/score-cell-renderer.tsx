"use client";

import type { CustomCellRendererProps } from "ag-grid-react";
import type { ProspectData } from "@/types/api";
import { ScoreBadge } from "../score-badge";

export function ScoreCellRenderer(props: CustomCellRendererProps<ProspectData>) {
  const { data } = props;
  if (!data) return null;

  return (
    <div className="flex items-center h-full">
      <ScoreBadge score={data.best_segment_score ?? 0} />
    </div>
  );
}
