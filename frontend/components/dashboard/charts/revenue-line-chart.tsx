"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { TRENDS_COLORS } from "@/constants/colors";
import type { TrendsGranularity } from "@/lib/api";

export interface SeriesConfig {
  dataKey: string;
  name: string;
  color: string;
}

interface RevenueLineChartProps {
  data: Record<string, string | number>[];
  granularity: TrendsGranularity;
  series?: SeriesConfig[];
}

function formatCurrency(value: number): string {
  if (value >= 1000000) {
    return `$${(value / 1000000).toFixed(1)}M`;
  }
  if (value >= 1000) {
    return `$${(value / 1000).toFixed(0)}K`;
  }
  return `$${value.toFixed(0)}`;
}

function formatPeriodLabel(period: string, granularity: TrendsGranularity): string {
  if (granularity === "daily") {
    // "2024-01-15" -> "Jan 15"
    const date = new Date(period + "T00:00:00");
    return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  }
  if (granularity === "weekly") {
    // "2024-W03" or "2024-01-15" -> "Jan 15"
    if (period.includes("W")) {
      return period;
    }
    const date = new Date(period + "T00:00:00");
    return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  }
  // monthly: "2024-01" -> "Jan 2024"
  const parts = period.split("-");
  if (parts.length < 2 || isNaN(Number(parts[0])) || isNaN(Number(parts[1]))) {
    return period;
  }
  const date = new Date(Number(parts[0]), Number(parts[1]) - 1);
  return date.toLocaleDateString("en-US", { month: "short", year: "numeric" });
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: Array<{
    name: string;
    value: number;
    color: string;
  }>;
  label?: string;
  granularity: TrendsGranularity;
}

function CustomTooltip({ active, payload, label, granularity }: CustomTooltipProps) {
  if (!active || !payload || !payload.length) return null;

  return (
    <div className="bg-white p-3 border rounded-md shadow-lg">
      <p className="font-semibold text-sm mb-1">
        {label ? formatPeriodLabel(label, granularity) : ""}
      </p>
      {payload.map((entry) => (
        <div key={entry.name} className="flex items-center gap-2 text-sm">
          <span
            className="w-2.5 h-2.5 rounded-full flex-shrink-0"
            style={{ backgroundColor: entry.color }}
          />
          <span className="text-gray-600">{entry.name}:</span>
          <span className="font-medium">{formatCurrency(entry.value)}</span>
        </div>
      ))}
    </div>
  );
}

export function RevenueLineChart({
  data,
  granularity,
  series,
}: RevenueLineChartProps) {
  const hideDots = data.length > 30;

  return (
    <ResponsiveContainer width="100%" height={320}>
      <LineChart data={data} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
        <XAxis
          dataKey="period"
          tickFormatter={(v) => formatPeriodLabel(v, granularity)}
          tick={{ fontSize: 12 }}
          axisLine={{ stroke: "#e5e7eb" }}
          tickLine={{ stroke: "#e5e7eb" }}
        />
        <YAxis
          tickFormatter={(v) => formatCurrency(v)}
          tick={{ fontSize: 12 }}
          axisLine={{ stroke: "#e5e7eb" }}
          tickLine={{ stroke: "#e5e7eb" }}
          width={70}
        />
        <Tooltip
          content={<CustomTooltip granularity={granularity} />}
        />
        {series ? (
          <>
            {series.map((s) => (
              <Line
                key={s.dataKey}
                type="monotone"
                dataKey={s.dataKey}
                name={s.name}
                stroke={s.color}
                strokeWidth={2}
                dot={hideDots ? false : { r: 3 }}
                activeDot={{ r: 5 }}
              />
            ))}
            {series.length > 1 && (
              <Legend
                formatter={(value: string) => (
                  <span className="text-gray-500 text-sm">{value}</span>
                )}
              />
            )}
          </>
        ) : (
          <Line
            type="monotone"
            dataKey="total_revenue"
            name="Total Revenue"
            stroke={TRENDS_COLORS.totalRevenue}
            strokeWidth={2}
            dot={hideDots ? false : { r: 3 }}
            activeDot={{ r: 5 }}
          />
        )}
      </LineChart>
    </ResponsiveContainer>
  );
}
