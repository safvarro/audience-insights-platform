"use client";

import type { DataSourceItem } from "@/app/api/admin/data-sources/route";
import { Button } from "@/components/ui/button";
import { Loader2, Pencil, Trash2 } from "lucide-react";

interface DataSourcesTableProps {
  dataSources: DataSourceItem[];
  isLoading: boolean;
  onEdit: (ds: DataSourceItem) => void;
  onDelete: (ds: DataSourceItem) => void;
}

function formatDate(dateStr: string): string {
  if (!dateStr) return "-";
  return new Date(dateStr).toLocaleDateString("en-US", {
    month: "short",
    year: "numeric",
  });
}

export default function DataSourcesTable({
  dataSources,
  isLoading,
  onEdit,
  onDelete,
}: DataSourcesTableProps) {
  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (dataSources.length === 0) {
    return (
      <div className="flex items-center justify-center py-12 text-muted-foreground">
        No data sources found
      </div>
    );
  }

  return (
    <div className="overflow-auto rounded-md border max-h-[400px]">
      <table className="w-full text-sm">
        <thead className="bg-muted border-b sticky top-0 z-10">
          <tr>
            <th className="px-4 py-3 text-left font-medium">Name</th>
            <th className="px-4 py-3 text-left font-medium">Display Name</th>
            <th className="px-4 py-3 text-left font-medium">Description</th>
            <th className="px-4 py-3 text-left font-medium">Created</th>
            <th className="px-4 py-3 text-left font-medium">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {dataSources.map((ds) => (
            <tr key={ds.id} className="hover:bg-muted/30 transition-colors">
              <td className="px-4 py-3 font-medium font-mono text-xs">
                {ds.name}
              </td>
              <td className="px-4 py-3">{ds.display_name || "-"}</td>
              <td className="px-4 py-3 text-muted-foreground max-w-[200px] truncate">
                {ds.description || "-"}
              </td>
              <td className="px-4 py-3 text-muted-foreground">
                {formatDate(ds.created_at)}
              </td>
              <td className="px-4 py-3">
                <div className="flex items-center gap-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onEdit(ds)}
                  >
                    <Pencil className="h-4 w-4" />
                    Edit
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-destructive hover:text-destructive"
                    onClick={() => onDelete(ds)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
