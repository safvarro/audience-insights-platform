"use client";

import { Mail } from "lucide-react";
import type { CustomCellRendererProps } from "ag-grid-react";
import type { ProspectData } from "@/types/api";
import { CopyButton } from "@/components/ui/copy-button";
import { resolveProspectContacts } from "@/lib/utils";

export function EmailCellRenderer(props: CustomCellRendererProps<ProspectData>) {
  const { data } = props;
  if (!data) return null;

  const { emails } = resolveProspectContacts(data);
  const primaryEmail = emails[0];

  if (!primaryEmail) {
    return (
      <div className="flex items-center h-full">
        <span className="text-zinc-400">—</span>
      </div>
    );
  }

  return (
    <div className="group flex items-center justify-between h-full gap-2">
      <a
        href={`mailto:${primaryEmail}`}
        className="inline-flex items-center gap-2 text-sm text-zinc-600 hover:text-indigo-600 transition-colors truncate min-w-0"
        title={primaryEmail}
      >
        <Mail className="h-4 w-4 flex-shrink-0" />
        <span className="truncate">{primaryEmail}</span>
      </a>
      <CopyButton value={primaryEmail} />
    </div>
  );
}
