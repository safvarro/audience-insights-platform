"use client";

import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";

interface AdminFilterBarProps {
  searchQuery: string;
  onSearchChange: (query: string) => void;
  totalCount: number;
  isLoading: boolean;
}

export default function AdminFilterBar({
  searchQuery,
  onSearchChange,
  totalCount,
  isLoading,
}: AdminFilterBarProps) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div className="relative flex-1 max-w-sm">
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          placeholder="Search by name or email..."
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          className="pl-9"
        />
      </div>
      <div className="text-sm text-muted-foreground">
        {isLoading ? "Loading..." : `${totalCount} user${totalCount !== 1 ? "s" : ""}`}
      </div>
    </div>
  );
}
