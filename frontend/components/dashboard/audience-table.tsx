"use client";

import { PieChart, Pie, Cell, ResponsiveContainer } from "recharts";
import { cn } from "@/lib/utils";
import { getAudienceColor } from "@/constants/colors";
import { Info } from "lucide-react";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";

type Audience = {
  name: string;
  purchases: number;
  revenue: number;
  description: string;
};

type AudienceTableProps = {
  audiences: Audience[];
  selectedAudience?: string;
  onSelectAudience?: (name: string) => void;
  simplified?: boolean;
};

export function AudienceTable({
  audiences,
  selectedAudience,
  onSelectAudience,
  simplified = false,
}: AudienceTableProps) {
  const totalRevenue = audiences.reduce((sum, a) => sum + a.revenue, 0);
  const allZero = totalRevenue === 0;

  const chartData = audiences.map((item, i) => ({
    name: item.name,
    value: allZero ? 1 : item.revenue,
    fill: getAudienceColor(item.name, i),
  }));
  const selectedAudienceData = audiences.find(
    (a) => a.name === selectedAudience,
  );

  if (simplified) {
    return (
      <div className="flex flex-col gap-1">
        <div className="grid grid-cols-[2.5rem_1fr] px-2 pb-1 text-sm font-medium text-muted-foreground">
          <span>Rank</span>
          <span>Audience</span>
        </div>
        {audiences.map((item, i) => {
          const isSelected = selectedAudience === item.name;
          return (
            <div
              key={item.name}
              onClick={() => onSelectAudience?.(isSelected ? "" : item.name)}
              className={cn(
                "grid grid-cols-[2.5rem_1fr] px-2 py-2 rounded-lg border transition-all",
                onSelectAudience && "cursor-pointer",
                isSelected
                  ? "border-gray-400 bg-gray-100"
                  : "border-transparent hover:border-gray-300 hover:bg-gray-50",
              )}
            >
              <span className="font-medium text-sm pt-0.5">#{i + 1}</span>
              <div>
                <div className="flex items-center gap-2">
                  <span
                    style={{ backgroundColor: getAudienceColor(item.name, i) }}
                    className="w-3 h-3 rounded-full inline-block shrink-0 mt-0.5"
                  />
                  <p className="font-medium" style={{ fontSize: "15px" }}>{item.name}</p>
                </div>
                {item.description && (
                  <p
                    className={cn(
                      "text-muted-foreground mt-0.5 leading-snug",
                      !isSelected && "line-clamp-2",
                    )}
                    style={{ fontSize: "15px" }}
                  >
                    {item.description}
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  return (
    <div className="flex items-center gap-4">
      {/* Revenue Donut Chart */}
      <div className="w-56 h-56 shrink-0 relative">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              dataKey="value"
              nameKey="name"
              innerRadius={65}
              outerRadius={95}
              paddingAngle={5}
              cornerRadius={8}
              onClick={(data) =>
                onSelectAudience?.(
                  data.name === selectedAudience ? "" : data.name,
                )
              }
            >
              {chartData.map((entry) => (
                <Cell
                  key={entry.name}
                  fill={entry.fill}
                  opacity={
                    !selectedAudience || selectedAudience === entry.name
                      ? 1
                      : 0.3
                  }
                  cursor={onSelectAudience ? "pointer" : "default"}
                />
              ))}
            </Pie>
          </PieChart>
        </ResponsiveContainer>

        {/* Center label */}
        <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
          <span className="text-sm text-muted-foreground w-36 text-center truncate">
            {selectedAudienceData ? selectedAudienceData.name : "Total Revenue"}
          </span>
          <span className="text-2xl font-bold">
            $
            {selectedAudienceData
              ? selectedAudienceData.revenue.toLocaleString("en-US")
              : totalRevenue.toLocaleString("en-US")}
          </span>
        </div>
      </div>

      {/* Table */}
      <table className="w-full">
        <thead>
          <tr className="text-left text-sm text-muted-foreground">
            <th className="pb-2 font-medium">Audience</th>
            <th className="pb-2 font-medium">Rank</th>
            <th className="pb-2 font-medium">Revenue</th>
            <th className="pb-2 font-medium">Purchases</th>
          </tr>
        </thead>
        <tbody>
          {audiences.map((item, i) => (
            <tr
              key={item.name}
              onClick={() =>
                onSelectAudience?.(
                  item.name === selectedAudience ? "" : item.name,
                )
              }
              className={cn(
                onSelectAudience && "cursor-pointer transition-colors hover:bg-gray-100",
                selectedAudience === item.name && "bg-gray-200",
              )}
            >
              <td className="pl-2 rounded-l-md">
                <div className="flex items-center gap-2">
                  <span
                    style={{ backgroundColor: getAudienceColor(item.name, i) }}
                    className="w-3 h-3 rounded-full inline-block shrink-0"
                  />
                  <p className="text-sm truncate">{item.name}</p>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Info className="h-4 w-4 text-muted-foreground shrink-0 cursor-help" />
                    </TooltipTrigger>
                    <TooltipContent
                      side="top"
                      showArrow={false}
                      className="max-w-xs bg-white/80 text-foreground border border-border/50 shadow-lg backdrop-blur-sm"
                    >
                      {item.description}
                    </TooltipContent>
                  </Tooltip>
                </div>
              </td>
              <td className="py-2 px-2">#{i + 1}</td>
              <td className="py-2 px-2 font-medium">
                ${item.revenue.toLocaleString("en-US")}
              </td>
              <td className="py-2 px-2 font-medium rounded-r-md">{item.purchases}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
