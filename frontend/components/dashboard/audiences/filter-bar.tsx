"use client";

import { AudienceCombobox } from "@/components/ui/audience-combobox";

interface Audience {
  name: string;
  purchases: number;
  revenue: number;
}

interface FilterBarProps {
  audiences: Audience[];
  selectedAudience: string;
  onAudienceChange: (audience: string) => void;
}

export function FilterBar({
  audiences,
  selectedAudience,
  onAudienceChange,
}: FilterBarProps) {
  return (
    <div className="flex items-center gap-3">
      <p className="font-semibold">Audience:</p>
      <AudienceCombobox
        audiences={audiences}
        value={selectedAudience}
        onValueChange={onAudienceChange}
      />
    </div>
  );
}
