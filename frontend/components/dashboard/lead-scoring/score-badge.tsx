"use client";

import { cn } from "@/lib/utils";

interface ScoreBadgeProps {
  score: number;
  showProgressBar?: boolean;
  className?: string;
}

function getScoreConfig(score: number) {
  if (score >= 88) {
    return {
      label: "Strong Match",
      bgColor: "bg-green-100",
      textColor: "text-green-700",
      barColor: "bg-green-500",
    };
  }
  if (score >= 85) {
    return {
      label: "Good Match",
      bgColor: "bg-blue-100",
      textColor: "text-blue-700",
      barColor: "bg-blue-500",
    };
  }
  return {
    label: "Moderate",
    bgColor: "bg-gray-100",
    textColor: "text-gray-700",
    barColor: "bg-gray-500",
  };
}

export function ScoreBadge({
  score,
  showProgressBar = false,
  className,
}: ScoreBadgeProps) {
  const safeScore = score ?? 0;
  const config = getScoreConfig(safeScore);

  return (
    <div className={cn("flex flex-col gap-2", className)}>
      <span
        className={cn(
          "inline-flex items-center justify-center rounded-md px-2.5 py-1 text-sm font-semibold w-15",
          config.bgColor,
          config.textColor,
        )}
      >
        {safeScore.toFixed(2)}
      </span>
      {showProgressBar && (
        <div className="h-2 w-28 bg-gray-100 rounded-full overflow-hidden">
          <div
            className={cn(
              "h-full rounded-full transition-all",
              config.barColor,
            )}
            style={{ width: `${safeScore}%` }}
          />
        </div>
      )}
    </div>
  );
}
