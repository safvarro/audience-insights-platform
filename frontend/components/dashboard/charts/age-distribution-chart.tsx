"use client";

import type { AgeDataPoint } from "@/lib/transformers/demographics";
import { useMemo } from "react";

interface AgeDistributionChartProps {
  data: AgeDataPoint[];
  maxBarHeight?: number;
}

export function AgeDistributionChart({
  data,
  maxBarHeight = 120,
}: AgeDistributionChartProps) {
  const maxValue = useMemo(
    () => data.length > 0 ? Math.max(...data.map((d) => d.percentage)) : 0,
    [data],
  );

  return (
    <div className="flex items-end justify-between gap-2 h-48">
      {data.map((item) => (
        <AgeBar
          key={item.ageGroup}
          ageGroup={item.ageGroup}
          percentage={item.percentage}
          maxValue={maxValue}
          maxBarHeight={maxBarHeight}
        />
      ))}
    </div>
  );
}

interface AgeBarProps {
  ageGroup: string;
  percentage: number;
  maxValue: number;
  maxBarHeight: number;
}

function AgeBar({ ageGroup, percentage, maxValue, maxBarHeight }: AgeBarProps) {
  const height = `${(percentage / maxValue) * maxBarHeight}px`;

  return (
    <div className="flex-1 flex flex-col items-center gap-1">
      <div className="flex flex-col items-center h-36 justify-end">
        <span className="text-base font-semibold text-foreground mb-1">
          {percentage}%
        </span>
        <div
          className="w-16 bg-blue-500 rounded-t"
          style={{ height }}
        />
      </div>
      <span className="text-sm text-muted-foreground text-center min-h-10">
        {ageGroup}
      </span>
    </div>
  );
}
