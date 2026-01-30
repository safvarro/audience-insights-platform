import { DEFAULT_DOMAIN_COLOR, DOMAIN_COLORS } from "@/constants/colors";
import { cn } from "@/lib/utils";

interface DomainBadgeProps {
  domain: string;
  className?: string;
}

export function DomainBadge({ domain, className }: DomainBadgeProps) {
  const colors = DOMAIN_COLORS[domain.toUpperCase()] || DEFAULT_DOMAIN_COLOR;

  return (
    <span
      className={cn(
        "px-2 py-1 text-xs font-medium rounded",
        colors.bg,
        colors.text,
        className
      )}
    >
      {domain}
    </span>
  );
}

interface LiftBadgeProps {
  lift: number;
  className?: string;
}

export function LiftBadge({ lift, className }: LiftBadgeProps) {
  const safeLift = lift ?? 0;
  return (
    <span
      className={cn(
        "px-2 py-1 rounded text-xs font-semibold",
        safeLift >= 1
          ? "bg-green-100 text-green-700"
          : "bg-red-100 text-red-700",
        className
      )}
    >
      {safeLift.toFixed(2)}x
    </span>
  );
}
