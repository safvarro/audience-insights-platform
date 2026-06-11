"use client";

interface AffinityDonutChartProps {
  purchasedPercent: number;
  purchasedLabel: string;
  color: string;
  buyers: string;
  avgOrder: string;
}

export function AffinityDonutChart({
  purchasedPercent,
  purchasedLabel,
  color,
  buyers,
  avgOrder,
}: AffinityDonutChartProps) {
  // Defensive defaults for safety
  const safePercent = purchasedPercent ?? 0;
  const notPurchasedPercent = 100 - safePercent;
  const gradient = `conic-gradient(
    ${color} 0% ${safePercent}%,
    #e5e7eb ${safePercent}% 100%
  )`;

  return (
    <div className="flex flex-col items-center">
      <div className="relative w-36 h-36 mb-4">
        <div
          className="w-full h-full rounded-full"
          style={{ background: gradient }}
        />
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="w-24 h-24 bg-white rounded-full flex flex-col items-center justify-center">
            <span className="text-2xl font-bold">{safePercent}%</span>
            <span className="text-xs text-muted-foreground">Purchased</span>
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-2 w-full mb-4">
        <div className="flex items-center gap-2">
          <div
            className="w-3 h-3 rounded"
            style={{ backgroundColor: color }}
          />
          <span className="text-sm text-muted-foreground">{purchasedLabel}:</span>
          <span className="text-base font-semibold text-foreground">{safePercent}%</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded bg-gray-200" />
          <span className="text-sm text-muted-foreground">Did Not Purchase:</span>
          <span className="text-base font-semibold text-foreground">{notPurchasedPercent}%</span>
        </div>
      </div>

      <div className="w-full border-t pt-4">
        <div className="flex justify-between">
          <div className="text-center">
            <p className="text-xs text-muted-foreground uppercase">Buyers</p>
            <p className="text-lg font-semibold">{buyers}</p>
          </div>
          <div className="text-center">
            <p className="text-xs text-muted-foreground uppercase">Avg Order</p>
            <p className="text-lg font-semibold">{avgOrder}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
