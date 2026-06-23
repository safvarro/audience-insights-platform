"use client";

import { useState } from "react";
import { Check, ChevronsUpDown, MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { cn } from "@/lib/utils";
import type { ProspectFilters } from "@/lib/api";

// Re-exported so geo-settings-popover.tsx can import from here
export const US_STATES = [
  { value: "AL", label: "Alabama" },
  { value: "AK", label: "Alaska" },
  { value: "AZ", label: "Arizona" },
  { value: "AR", label: "Arkansas" },
  { value: "CA", label: "California" },
  { value: "CO", label: "Colorado" },
  { value: "CT", label: "Connecticut" },
  { value: "DE", label: "Delaware" },
  { value: "DC", label: "District of Columbia" },
  { value: "FL", label: "Florida" },
  { value: "GA", label: "Georgia" },
  { value: "HI", label: "Hawaii" },
  { value: "ID", label: "Idaho" },
  { value: "IL", label: "Illinois" },
  { value: "IN", label: "Indiana" },
  { value: "IA", label: "Iowa" },
  { value: "KS", label: "Kansas" },
  { value: "KY", label: "Kentucky" },
  { value: "LA", label: "Louisiana" },
  { value: "ME", label: "Maine" },
  { value: "MD", label: "Maryland" },
  { value: "MA", label: "Massachusetts" },
  { value: "MI", label: "Michigan" },
  { value: "MN", label: "Minnesota" },
  { value: "MS", label: "Mississippi" },
  { value: "MO", label: "Missouri" },
  { value: "MT", label: "Montana" },
  { value: "NE", label: "Nebraska" },
  { value: "NV", label: "Nevada" },
  { value: "NH", label: "New Hampshire" },
  { value: "NJ", label: "New Jersey" },
  { value: "NM", label: "New Mexico" },
  { value: "NY", label: "New York" },
  { value: "NC", label: "North Carolina" },
  { value: "ND", label: "North Dakota" },
  { value: "OH", label: "Ohio" },
  { value: "OK", label: "Oklahoma" },
  { value: "OR", label: "Oregon" },
  { value: "PA", label: "Pennsylvania" },
  { value: "RI", label: "Rhode Island" },
  { value: "SC", label: "South Carolina" },
  { value: "SD", label: "South Dakota" },
  { value: "TN", label: "Tennessee" },
  { value: "TX", label: "Texas" },
  { value: "UT", label: "Utah" },
  { value: "VT", label: "Vermont" },
  { value: "VA", label: "Virginia" },
  { value: "WA", label: "Washington" },
  { value: "WV", label: "West Virginia" },
  { value: "WI", label: "Wisconsin" },
  { value: "WY", label: "Wyoming" },
] as const;

export function formatChipLabel(group: ProspectFilters): string {
  const parts: string[] = [];
  if (group.city && group.state) {
    parts.push(`${group.city}, ${group.state}`);
  } else if (group.city) {
    parts.push(group.city);
  } else if (group.state) {
    parts.push(group.state);
  }
  if (group.zip) parts.push(group.zip);
  return parts.join(" · ");
}

interface LocationGroupsFilterProps {
  groups: ProspectFilters[];
  onChange: (groups: ProspectFilters[]) => void;
}

export function LocationGroupsFilter({ groups, onChange }: LocationGroupsFilterProps) {
  const [open, setOpen] = useState(false);
  const [stateOpen, setStateOpen] = useState(false);
  const [localState, setLocalState] = useState("");
  const [localCity, setLocalCity] = useState("");
  const [localZip, setLocalZip] = useState("");

  const canAdd = Boolean(localState || localCity || localZip);

  const selectedStateLabel = localState
    ? US_STATES.find((s) => s.value === localState)?.label
    : undefined;

  function handleAdd() {
    if (!canAdd) return;
    const newGroup: ProspectFilters = {};
    if (localState) newGroup.state = localState;
    if (localCity) newGroup.city = localCity;
    if (localZip) newGroup.zip = localZip;
    onChange([...groups, newGroup]);
    setLocalState("");
    setLocalCity("");
    setLocalZip("");
    setOpen(false);
  }

  function handleRemove(index: number) {
    onChange(groups.filter((_, i) => i !== index));
  }

  const addButton = (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        {groups.length === 0 ? (
          <Button
            variant="outline"
            className="flex items-center gap-2 h-10 px-3 cursor-pointer bg-white border-dashed text-muted-foreground"
          >
            <MapPin className="h-4 w-4 shrink-0" />
            <span className="hidden lg:inline">Add Location</span>
          </Button>
        ) : (
          <Button
            variant="outline"
            className="h-9 px-3 border-dashed text-muted-foreground cursor-pointer bg-white"
          >
            + add
          </Button>
        )}
      </PopoverTrigger>
      <PopoverContent align="start" className="w-64 p-3 bg-white space-y-3">
        <p className="text-sm font-medium">New Location</p>

        {/* State combobox */}
        <div>
          <label className="text-xs text-muted-foreground mb-1.5 block">State</label>
          <Popover open={stateOpen} onOpenChange={setStateOpen}>
            <PopoverTrigger asChild>
              <Button
                variant="outline"
                role="combobox"
                aria-expanded={stateOpen}
                className="w-full justify-between h-9 bg-white font-normal cursor-pointer"
              >
                {selectedStateLabel ?? "Select state..."}
                <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
              </Button>
            </PopoverTrigger>
            <PopoverContent className="w-56 p-0 bg-white" align="start">
              <Command className="bg-white">
                <CommandInput placeholder="Search state..." />
                <CommandList>
                  <CommandEmpty>No state found.</CommandEmpty>
                  <CommandGroup>
                    {US_STATES.map((s) => (
                      <CommandItem
                        key={s.value}
                        value={s.label}
                        onSelect={() => {
                          setLocalState(s.value === localState ? "" : s.value);
                          setStateOpen(false);
                        }}
                        className="cursor-pointer"
                      >
                        <Check
                          className={cn(
                            "mr-2 h-4 w-4",
                            localState === s.value ? "opacity-100" : "opacity-0"
                          )}
                        />
                        {s.label}
                      </CommandItem>
                    ))}
                  </CommandGroup>
                </CommandList>
              </Command>
            </PopoverContent>
          </Popover>
        </div>

        {/* City */}
        <div>
          <label className="text-xs text-muted-foreground mb-1.5 block">City</label>
          <Input
            placeholder="Enter city name"
            value={localCity}
            onChange={(e) => setLocalCity(e.target.value)}
            className="h-9 bg-white"
          />
        </div>

        {/* ZIP */}
        <div>
          <label className="text-xs text-muted-foreground mb-1.5 block">ZIP Code</label>
          <Input
            placeholder="Enter ZIP code"
            value={localZip}
            onChange={(e) => setLocalZip(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleAdd()}
            className="h-9 bg-white"
          />
        </div>

        <div className="flex gap-2">
          <Button
            size="sm"
            onClick={handleAdd}
            disabled={!canAdd}
            className="flex-1"
          >
            Add
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setLocalState("");
              setLocalCity("");
              setLocalZip("");
              setOpen(false);
            }}
            className="bg-white"
          >
            Cancel
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );

  if (groups.length === 0) {
    return addButton;
  }

  return (
    <div className="flex items-center gap-1.5 flex-wrap">
      <MapPin className="h-4 w-4 shrink-0 text-muted-foreground" />
      {groups.map((group, index) => (
        <div
          key={index}
          className="flex items-center gap-1 bg-white border border-input rounded-md px-3 h-9 text-sm text-foreground"
        >
          <span>{formatChipLabel(group)}</span>
          <button
            onClick={() => handleRemove(index)}
            className="text-muted-foreground hover:text-foreground cursor-pointer ml-0.5 leading-none"
            aria-label={`Remove location ${formatChipLabel(group)}`}
          >
            ×
          </button>
        </div>
      ))}
      {addButton}
    </div>
  );
}
