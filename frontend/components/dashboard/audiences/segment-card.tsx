"use client";

import {
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { getAudienceColor } from "@/constants/colors";
import { getSlugFromCategory } from "@/lib/api";
import type { PersonaData } from "@/types/api";
import { AlertCircle, ArrowRight } from "lucide-react";
import Link from "next/link";
import { useMemo } from "react";
import { SegmentRevenueChart } from "./segment-revenue-chart";

interface SegmentCardProps {
  category: string;
  personas: PersonaData[] | undefined;
  isLoading: boolean;
  error: Error | null;
}

export function SegmentCard({
  category,
  personas,
  isLoading,
  error,
}: SegmentCardProps) {
  const slug = getSlugFromCategory(category);
  const sortedPersonas = useMemo(
    () =>
      personas
        ? [...personas].sort((a, b) => {
            if (a.name === "Unknown") return 1;
            if (b.name === "Unknown") return -1;
            return b.revenue - a.revenue;
          })
        : [],
    [personas]
  );

  const allRevenueZero = sortedPersonas.length > 0 && sortedPersonas.every((p) => p.revenue === 0);

  return (
    <Link href={`/dashboard/audiences/${slug}`}>
      <Card className="hover:shadow-md transition-shadow cursor-pointer h-full">
        <CardHeader>
          <CardTitle className="text-lg text-foreground">
            {category}
          </CardTitle>
        </CardHeader>

        <CardContent>
          {isLoading ? (
            <LoadingSkeleton />
          ) : error ? (
            <ErrorState />
          ) : sortedPersonas.length > 0 ? (
            <div className="flex items-start gap-4">
              {!allRevenueZero && <SegmentRevenueChart personas={sortedPersonas} />}
              <PersonaList personas={sortedPersonas} showRevenue={!allRevenueZero} />
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              No persona data available
            </p>
          )}
        </CardContent>

        <CardFooter>
          <span className="text-sm text-primary font-medium flex items-center gap-1">
            View Insights <ArrowRight className="h-4 w-4" />
          </span>
        </CardFooter>
      </Card>
    </Link>
  );
}

function PersonaList({ personas, showRevenue = true }: { personas: PersonaData[]; showRevenue?: boolean }) {
  return (
    <div className="flex-1 min-w-0 space-y-2">
      {personas.map((p, i) => (
        <div key={p.name} className="flex items-center gap-2">
          <span
            className="w-2.5 h-2.5 rounded-full shrink-0"
            style={{
              backgroundColor: getAudienceColor(p.name, i),
            }}
          />
          <span className="text-sm truncate flex-1">{p.name}</span>
          {showRevenue && (
            <span className="text-sm font-medium text-foreground shrink-0">
              ${p.revenue.toLocaleString("en-US")}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

function LoadingSkeleton() {
  return (
    <div className="flex items-start gap-4">
      <Skeleton className="w-36 h-36 rounded-full shrink-0" />
      <div className="flex-1 space-y-3 pt-2">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-4/5" />
        <Skeleton className="h-4 w-3/5" />
        <Skeleton className="h-4 w-4/5" />
      </div>
    </div>
  );
}

function ErrorState() {
  return (
    <div className="flex items-center gap-2 text-red-600 text-sm">
      <AlertCircle className="h-4 w-4" />
      <span>Failed to load persona data</span>
    </div>
  );
}
