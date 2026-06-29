"use client";

import { PieChart, Pie, Cell, ResponsiveContainer } from "recharts";
import { getAudienceColor } from "@/constants/colors";
import type { PersonaData } from "@/types/api";

interface SegmentRevenueChartProps {
  personas: PersonaData[];
}

export function SegmentRevenueChart({ personas }: SegmentRevenueChartProps) {
  const chartData = personas.map((p, i) => ({
    name: p.name,
    value: p.revenue,
    fill: getAudienceColor(p.name, i),
  }));

  const totalRevenue = personas.reduce((sum, p) => sum + p.revenue, 0);

  return (
    <div className="w-36 h-36 shrink-0 relative pointer-events-none">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={chartData}
            dataKey="value"
            nameKey="name"
            innerRadius={45}
            outerRadius={65}
            paddingAngle={3}
            cornerRadius={6}
          >
            {chartData.map((entry) => (
              <Cell key={entry.name} fill={entry.fill} />
            ))}
          </Pie>
        </PieChart>
      </ResponsiveContainer>

      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-xs text-muted-foreground">Total</span>
        <span className="text-sm font-semibold text-foreground">
          ${totalRevenue.toLocaleString("en-US")}
        </span>
      </div>
    </div>
  );
}
