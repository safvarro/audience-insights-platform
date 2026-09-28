import { cn } from "@/lib/utils";
import { PROGRESS_BAR_COLORS, type ProgressBarColor } from "@/constants/colors";

interface ProgressBarProps {
  value: number | string;
  color?: ProgressBarColor;
  label?: string;
  showValue?: boolean;
  className?: string;
}

export function ProgressBar({
  value,
  color = "blue",
  label,
  showValue = true,
  className,
}: ProgressBarProps) {
  const percentage = typeof value === "string" ? value : `${value}%`;
  const colorClass = PROGRESS_BAR_COLORS[color];

  return (
    <div className={cn("space-y-1", className)}>
      {(label || showValue) && (
        <div className="flex justify-between items-baseline">
          {label && <span className="text-sm font-medium">{label}</span>}
          {showValue && <span className="text-base font-semibold text-foreground">{percentage}</span>}
        </div>
      )}
      <div className="h-3 bg-gray-100 rounded-full overflow-hidden">
        <div
          className={cn("h-full rounded-full", colorClass)}
          style={{ width: percentage }}
        />
      </div>
    </div>
  );
}

interface DistributionBarProps {
  items: Array<{
    label: string;
    percentage: string;
  }>;
  color?: ProgressBarColor;
  limit?: number;
}

export function DistributionBars({ items, color = "blue", limit }: DistributionBarProps) {
  const displayItems = limit ? items.slice(0, limit) : items;

  return (
    <div className="space-y-3">
      {displayItems.map((item) => (
        <ProgressBar
          key={item.label}
          value={item.percentage}
          color={color}
          label={item.label}
        />
      ))}
    </div>
  );
}
