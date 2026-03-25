"use client";

import { CopyButton } from "@/components/ui/copy-button";
import { cleanPhoneNumber, formatPhoneNumber } from "@/lib/utils";
import type { ProspectData } from "@/types/api";
import type { CustomCellRendererProps } from "ag-grid-react";
import { Phone } from "lucide-react";

export function PhoneCellRenderer(props: CustomCellRendererProps<ProspectData>) {
  const { value } = props;
  if (!value) {
    return (
      <div className="flex items-center h-full">
        <span className="text-zinc-400">—</span>
      </div>
    );
  }

  const cleanedPhone = cleanPhoneNumber(value);
  const formattedPhone = formatPhoneNumber(value);

  return (
    <div className="group flex items-center justify-between h-full gap-2">
      <a
        href={`tel:${cleanedPhone}`}
        className="inline-flex items-center gap-2 text-sm text-zinc-600 hover:text-indigo-600 transition-colors"
        title={cleanedPhone}
      >
        <Phone className="h-4 w-4 flex-shrink-0" />
        <span>{formattedPhone}</span>
      </a>
      <CopyButton value={cleanedPhone} />
    </div>
  );
}
