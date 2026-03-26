"use client";

import { useMemo } from "react";
import { CHART_COLORS } from "@/constants/colors";
import type { GenderDataPoint } from "@/lib/transformers/demographics";

interface GenderDistributionChartProps {
  data: GenderDataPoint[];
}

export function GenderDistributionChart({ data }: GenderDistributionChartProps) {
  const { gradient, sortedData } = useMemo(() => {
    const sorted = [...data].sort((a, b) => b.percentage - a.percentage);

    let currentAngle = 0;
    const segments: string[] = [];

    sorted.forEach((item) => {
      const color =
        item.gender === "Female" ? CHART_COLORS.femaleHex : item.gender === "Male" ? CHART_COLORS.maleHex : CHART_COLORS.othersHex;
      const endAngle = currentAngle + (item.percentage / 100) * 360;
      segments.push(`${color} ${currentAngle}deg ${endAngle}deg`);
      currentAngle = endAngle;
    });

    return {
      gradient: `conic-gradient(${segments.join(", ")})`,
      sortedData: sorted,
    };
  }, [data]);

  return (
    <div className="flex items-center justify-center gap-8 h-48">
      <div
        className="w-32 h-32 rounded-full"
        style={{ background: gradient }}
      />
      <div className="flex flex-col gap-3">
        {sortedData.map((item) => (
          <LegendItem
            key={item.gender}
            gender={item.gender}
            percentage={item.percentage}
          />
        ))}
      </div>
    </div>
  );
}

interface LegendItemProps {
  gender: string;
  percentage: number;
}

function LegendItem({ gender, percentage }: LegendItemProps) {
  const colorClass =
    gender === "Female" ? CHART_COLORS.female : gender === "Male" ? CHART_COLORS.male : CHART_COLORS.others;

  return (
    <div className="flex items-center gap-2">
      <div className={`w-4 h-4 rounded ${colorClass}`} />
      <span className="text-sm text-muted-foreground">{gender}:</span>
      <span className="text-base font-semibold text-foreground">{percentage}%</span>
    </div>
  );
}
