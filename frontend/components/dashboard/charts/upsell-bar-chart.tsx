"use client";

export interface UpsellCategory {
  name: string;
  percentage: number;
}

interface UpsellBarChartProps {
  categories: UpsellCategory[];
  color?: "green" | "blue";
  maxHeight?: string;
}

const colorClasses = {
  green: "bg-green-300",
  blue: "bg-blue-300",
};

export function UpsellBarChart({ categories, color = "green", maxHeight }: UpsellBarChartProps) {
  return (
    <div
      className={`space-y-4 ${maxHeight ? "custom-scrollbar" : ""}`}
      style={maxHeight ? { maxHeight, overflowY: "auto" } : undefined}
    >
      {categories.map((category) => (
        <div key={category.name}>
          <div className="flex justify-between mb-1">
            <span className="text-sm">{category.name}</span>
            <span className="text-base font-semibold text-foreground">
              {category.percentage}%
            </span>
          </div>
          <div className="h-3 bg-gray-100 rounded-full overflow-hidden">
            <div
              className={`h-full ${colorClasses[color]} rounded-full transition-all duration-300`}
              style={{ width: `${category.percentage}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}
