import { ReactNode } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EMPTY_STATE_MESSAGES } from "@/constants/messages";
import { cn } from "@/lib/utils";

interface DataCardProps {
  title: string;
  subtitle?: string;
  isLoading: boolean;
  isEmpty: boolean;
  emptyMessage?: string;
  className?: string;
  children: ReactNode;
  /** If true and hasAudience=true, hide card when empty instead of showing emptyMessage */
  hideWhenEmpty?: boolean;
  /** Used with hideWhenEmpty to determine if we should hide or show "Select audience" message */
  hasAudience?: boolean;
}

function CardSkeleton() {
  return (
    <div className="space-y-3">
      <Skeleton className="h-4 w-3/4" />
      <Skeleton className="h-4 w-1/2" />
      <Skeleton className="h-4 w-2/3" />
    </div>
  );
}

export function DataCard({
  title,
  subtitle,
  isLoading,
  isEmpty,
  emptyMessage = EMPTY_STATE_MESSAGES.selectAudience,
  className,
  children,
  hideWhenEmpty = false,
  hasAudience = false,
}: DataCardProps) {
  // Hide card when: audience is selected, data is empty, and hideWhenEmpty is enabled
  if (hideWhenEmpty && hasAudience && isEmpty && !isLoading) {
    return null;
  }

  return (
    <Card className={cn(className)}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {subtitle && (
          <p className="text-sm text-muted-foreground">{subtitle}</p>
        )}
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <CardSkeleton />
        ) : isEmpty ? (
          <p className="text-muted-foreground">{emptyMessage}</p>
        ) : (
          children
        )}
      </CardContent>
    </Card>
  );
}

export function DataCardSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton
          key={i}
          className="h-4 w-full"
          style={{ width: `${100 - i * 15}%` }}
        />
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className="h-12 w-full" />
      ))}
    </div>
  );
}
