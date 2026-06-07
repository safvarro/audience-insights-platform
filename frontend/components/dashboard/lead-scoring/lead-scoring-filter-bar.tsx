"use client";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useCategories } from "@/hooks/use-audience-data";
import type { ProspectFilters } from "@/lib/api";
import { CheckCircle, Loader2, Search, Trash2, XCircle } from "lucide-react";
import { useMemo } from "react";
import { LocationGroupsFilter } from "./location-groups-filter";

interface LeadScoringFilterBarProps {
  searchQuery: string;
  onSearchChange: (value: string) => void;
  selectedCategory: string;
  onCategoryChange: (value: string) => void;
  contactStatusFilter: "all" | "contacted" | "not_contacted";
  onContactStatusChange: (value: "all" | "contacted" | "not_contacted") => void;
  selectedCount?: number;
  onMarkContacted?: () => void;
  onMarkNotContacted?: () => void;
  onDelete?: () => void;
  isBulkActionLoading?: boolean;
  hasContactedSelected?: boolean;
  hasUncontactedSelected?: boolean;
  locationGroups?: ProspectFilters[];
  onLocationGroupsChange?: (groups: ProspectFilters[]) => void;
  columnVisibilitySlot?: React.ReactNode;
  entityTypeSlot?: React.ReactNode;
}

export function LeadScoringFilterBar({
  searchQuery,
  onSearchChange,
  selectedCategory,
  onCategoryChange,
  contactStatusFilter,
  onContactStatusChange,
  selectedCount = 0,
  onMarkContacted,
  onMarkNotContacted,
  onDelete,
  isBulkActionLoading = false,
  hasContactedSelected = false,
  hasUncontactedSelected = false,
  locationGroups = [],
  onLocationGroupsChange,
  columnVisibilitySlot,
  entityTypeSlot,
}: LeadScoringFilterBarProps) {
  const { data: categoriesData, isLoading: isCategoriesLoading } =
    useCategories();

  const categories = useMemo(() => {
    if (!categoriesData?.categories) return ["All Categories"];
    return [
      "All Categories",
      ...categoriesData.categories.filter((cat) => cat !== "Unknown"),
    ];
  }, [categoriesData]);

  return (
    <div className="flex flex-col gap-2">
    <div className="flex items-center gap-2 xl:gap-3 overflow-x-auto">
      {entityTypeSlot && (
        <>
          {entityTypeSlot}
          <div className="h-6 w-px bg-border flex-shrink-0" />
        </>
      )}
      <div className="relative flex-1 min-w-[160px] max-w-xs xl:max-w-sm 2xl:max-w-md">
        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search by name or company..."
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          className="pl-10 h-10 bg-white"
        />
      </div>

      <div className="flex items-center gap-3">
        {selectedCount === 0 && (
          <span className="text-sm text-muted-foreground whitespace-nowrap">Category:</span>
        )}
        <Select
          value={selectedCategory}
          onValueChange={onCategoryChange}
          disabled={isCategoriesLoading}
        >
          <SelectTrigger className={`${selectedCount > 0 ? "w-[130px] xl:w-[140px]" : "w-[160px] xl:w-[180px]"} h-10 bg-white`}>
            {isCategoriesLoading ? (
              <div className="flex items-center gap-2">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Loading...</span>
              </div>
            ) : (
              <SelectValue placeholder="Select category" />
            )}
          </SelectTrigger>
          <SelectContent className="bg-white">
            {categories.map((category) => (
              <SelectItem key={category} value={category}>
                {category}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="flex items-center gap-3">
        {selectedCount === 0 && (
          <span className="text-sm text-muted-foreground whitespace-nowrap">Status:</span>
        )}
        <Select
          value={contactStatusFilter}
          onValueChange={(value) => onContactStatusChange(value as "all" | "contacted" | "not_contacted")}
        >
          <SelectTrigger className={`${selectedCount > 0 ? "w-[120px] xl:w-[130px]" : "w-[140px] xl:w-[160px]"} h-10 bg-white`}>
            <SelectValue placeholder="All Status" />
          </SelectTrigger>
          <SelectContent className="bg-white">
            <SelectItem value="all">All Status</SelectItem>
            <SelectItem value="contacted">Contacted</SelectItem>
            <SelectItem value="not_contacted">Not Contacted</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {onLocationGroupsChange && (
        <LocationGroupsFilter
          groups={locationGroups}
          onChange={onLocationGroupsChange}
        />
      )}

      {selectedCount > 0 ? (
        <div className="flex items-center gap-3 ml-auto">
          <span className="text-sm font-medium text-muted-foreground">
            {selectedCount} selected
          </span>
          {hasUncontactedSelected && (
            <Button
              variant="outline"
              onClick={onMarkContacted}
              disabled={isBulkActionLoading}
              className="flex items-center gap-2 h-10 px-2 lg:px-4 cursor-pointer"
            >
              {isBulkActionLoading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <CheckCircle className="h-4 w-4" />
              )}
              <span className="hidden lg:inline">Mark as Contacted</span>
            </Button>
          )}
          {hasContactedSelected && (
            <Button
              variant="outline"
              onClick={onMarkNotContacted}
              disabled={isBulkActionLoading}
              className="flex items-center gap-2 h-10 px-2 lg:px-4 cursor-pointer"
            >
              {isBulkActionLoading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <XCircle className="h-4 w-4" />
              )}
              <span className="hidden lg:inline">Mark as Not Contacted</span>
            </Button>
          )}
          <Button
            variant="destructive"
            onClick={onDelete}
            disabled={isBulkActionLoading}
            className="flex items-center gap-2 h-10 px-2 lg:px-4 cursor-pointer"
          >
            {isBulkActionLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Trash2 className="h-4 w-4" />
            )}
            <span className="hidden lg:inline">Delete</span>
          </Button>
          {columnVisibilitySlot}
        </div>
      ) : (
        <div className="flex items-center gap-2 ml-auto">
          {columnVisibilitySlot}
        </div>
      )}
    </div>
    </div>
  );
}
