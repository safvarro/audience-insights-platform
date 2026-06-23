"use client";

import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { format } from "date-fns";
import { Badge } from "@/components/ui/badge";
import { usePushHistory } from "@/hooks/use-salesforce";

export default function PushHistoryPage() {
  const { data: history, isLoading } = usePushHistory();

  return (
    <div className="p-6 max-w-4xl">
      {/* Breadcrumb */}
      <nav className="flex items-center gap-1 text-sm text-muted-foreground mb-6">
        <Link
          href="/dashboard/integrations"
          className="hover:text-foreground transition-colors"
        >
          Integrations
        </Link>
        <ChevronRight className="h-4 w-4" />
        <span className="text-foreground font-medium">Push History</span>
      </nav>

      <h1 className="text-2xl font-semibold mb-6">Push History</h1>

      {/* Table */}
      <div className="rounded-md border">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b bg-muted/50">
              <th className="px-4 py-3 text-left font-medium text-muted-foreground">Date</th>
              <th className="px-4 py-3 text-left font-medium text-muted-foreground">Trigger</th>
              <th className="px-4 py-3 text-right font-medium text-muted-foreground">Created</th>
              <th className="px-4 py-3 text-right font-medium text-muted-foreground">Enriched</th>
              <th className="px-4 py-3 text-right font-medium text-muted-foreground">Skipped</th>
              <th className="px-4 py-3 text-right font-medium text-muted-foreground">Failed</th>
            </tr>
          </thead>
          <tbody>
            {isLoading && (
              // Skeleton rows
              Array.from({ length: 5 }).map((_, i) => (
                <tr key={i} className="border-b last:border-0 animate-pulse">
                  <td className="px-4 py-3"><div className="h-4 w-40 bg-muted rounded" /></td>
                  <td className="px-4 py-3"><div className="h-5 w-20 bg-muted rounded-full" /></td>
                  <td className="px-4 py-3 text-right"><div className="h-4 w-6 bg-muted rounded ml-auto" /></td>
                  <td className="px-4 py-3 text-right"><div className="h-4 w-6 bg-muted rounded ml-auto" /></td>
                  <td className="px-4 py-3 text-right"><div className="h-4 w-6 bg-muted rounded ml-auto" /></td>
                  <td className="px-4 py-3 text-right"><div className="h-4 w-6 bg-muted rounded ml-auto" /></td>
                </tr>
              ))
            )}

            {!isLoading && (!history || history.length === 0) && (
              <tr>
                <td colSpan={6} className="px-4 py-12 text-center text-muted-foreground">
                  No push history yet. Push leads to Salesforce to see records here.
                </td>
              </tr>
            )}

            {!isLoading && history && history.map((record) => (
              <tr key={record.id} className="border-b last:border-0 hover:bg-muted/30 transition-colors">
                <td className="px-4 py-3 text-muted-foreground">
                  {format(new Date(record.timestamp), "MMM d, yyyy 'at' h:mm a")}
                </td>
                <td className="px-4 py-3">
                  <Badge variant={record.trigger === "Auto-push" ? "secondary" : "default"}>
                    {record.trigger}
                  </Badge>
                </td>
                <td className="px-4 py-3 text-right font-medium">{record.successful}</td>
                <td className="px-4 py-3 text-right font-medium text-amber-600">{record.enriched}</td>
                <td className="px-4 py-3 text-right text-muted-foreground">{record.skipped}</td>
                <td className="px-4 py-3 text-right text-destructive">{record.failed}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
