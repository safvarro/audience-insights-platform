"use client";

import { useMemo } from "react";

interface MaritalStatusDataPoint {
  status: string;
  percentage: number;
}

interface MaritalStatusChartProps {
  data: MaritalStatusDataPoint[];
}

const STATUS_COLORS: Record<string, { hex: string; bg: string }> = {
  Married: { hex: "#93C5FD", bg: "bg-blue-300" },
  Single: { hex: "#C4B5FD", bg: "bg-violet-300" },
  Divorced: { hex: "#FCD34D", bg: "bg-yellow-300" },
  Widowed: { hex: "#D1D5DB", bg: "bg-gray-300" },
  Others: { hex: "#9CA3AF", bg: "bg-gray-400" },
};

const DEFAULT_COLOR = { hex: "#9ca3af", bg: "bg-gray-400" };

function getStatusColor(status: string) {
  return STATUS_COLORS[status] || DEFAULT_COLOR;
}

export function MaritalStatusChart({ data }: MaritalStatusChartProps) {
  const sortedData = useMemo(() => {
    return [...data].sort((a, b) => b.percentage - a.percentage);
  }, [data]);

  return (
    <div className="space-y-4">
      <div className="h-3 w-full flex rounded-full overflow-hidden">
        {sortedData.map((item, index) => (
          <div
            key={item.status}
            className={index === 0 ? "rounded-l-full" : ""}
            style={{
              width: `${item.percentage}%`,
              backgroundColor: getStatusColor(item.status).hex,
            }}
          />
        ))}
      </div>

      <div className="flex flex-wrap gap-x-6 gap-y-2">
        {sortedData.map((item) => (
          <LegendItem
            key={item.status}
            status={item.status}
            percentage={item.percentage}
          />
        ))}
      </div>
    </div>
  );
}

interface LegendItemProps {
  status: string;
  percentage: number;
}

function LegendItem({ status, percentage }: LegendItemProps) {
  const colorClass = getStatusColor(status).bg;

  return (
    <div className="flex items-center gap-2">
      <div className={`w-3 h-3 rounded-full ${colorClass}`} />
      <span className="text-sm text-muted-foreground">{status}:</span>
      <span className="text-base font-semibold text-foreground">{percentage}%</span>
    </div>
  );
}
