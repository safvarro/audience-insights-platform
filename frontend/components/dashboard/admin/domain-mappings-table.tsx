"use client";

import type { DomainMappingItem } from "@/app/api/admin/domain-mappings/route";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Loader2, Pencil, Trash2 } from "lucide-react";

interface DomainMappingsTableProps {
  mappings: DomainMappingItem[];
  isLoading: boolean;
  onEdit: (mapping: DomainMappingItem) => void;
  onDelete: (mapping: DomainMappingItem) => void;
}

const FEATURE_LABELS: Record<string, string> = {
  audiences: "Audiences",
  "ai-chat": "AI Chat",
};

function formatDate(dateStr: string): string {
  if (!dateStr) return "-";
  return new Date(dateStr).toLocaleDateString("en-US", {
    month: "short",
    year: "numeric",
  });
}

function FeatureAccessBadges({
  access,
}: {
  access: Record<string, boolean> | null;
}) {
  if (!access) return <span className="text-muted-foreground">None</span>;

  const enabled = Object.entries(access).filter(([, v]) => v);
  if (enabled.length === 0)
    return <span className="text-muted-foreground">None</span>;

  return (
    <div className="flex items-center gap-1 flex-wrap">
      {enabled.map(([key]) => (
        <Badge key={key} variant="secondary" className="text-xs">
          {FEATURE_LABELS[key] ?? key}
        </Badge>
      ))}
    </div>
  );
}

export default function DomainMappingsTable({
  mappings,
  isLoading,
  onEdit,
  onDelete,
}: DomainMappingsTableProps) {
  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (mappings.length === 0) {
    return (
      <div className="flex items-center justify-center py-12 text-muted-foreground">
        No domain mappings found
      </div>
    );
  }

  return (
    <div className="overflow-auto rounded-md border max-h-[400px]">
      <table className="w-full text-sm">
        <thead className="bg-muted border-b sticky top-0 z-10">
          <tr>
            <th className="px-4 py-3 text-left font-medium">Domain</th>
            <th className="px-4 py-3 text-left font-medium">Data Source</th>
            <th className="px-4 py-3 text-left font-medium">
              Feature Access
            </th>
            <th className="px-4 py-3 text-left font-medium">Created</th>
            <th className="px-4 py-3 text-left font-medium">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {mappings.map((mapping) => (
            <tr
              key={mapping.id}
              className="hover:bg-muted/30 transition-colors"
            >
              <td className="px-4 py-3 font-medium font-mono text-xs">
                {mapping.domain}
              </td>
              <td className="px-4 py-3">{mapping.data_source_name}</td>
              <td className="px-4 py-3">
                <FeatureAccessBadges access={mapping.default_feature_access} />
              </td>
              <td className="px-4 py-3 text-muted-foreground">
                {formatDate(mapping.created_at)}
              </td>
              <td className="px-4 py-3">
                <div className="flex items-center gap-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onEdit(mapping)}
                  >
                    <Pencil className="h-4 w-4" />
                    Edit
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-destructive hover:text-destructive"
                    onClick={() => onDelete(mapping)}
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
