"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { Check, ChevronsUpDown, Loader2, MapPin, X } from "lucide-react";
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
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import {
  useGeoSettings,
  useUpdateGeoSettings,
  useClearGeoSettings,
} from "@/hooks/use-geo-settings";
import { US_STATES } from "./location-groups-filter";

export function GeoSettingsPopover() {
  const { data: geoSettings, isLoading } = useGeoSettings();
  const updateGeo = useUpdateGeoSettings();
  const clearGeo = useClearGeoSettings();

  const [localState, setLocalState] = useState("");
  const [localCity, setLocalCity] = useState("");
  const [localZip, setLocalZip] = useState("");
  const [radius, setRadius] = useState("");
  const [stateOpen, setStateOpen] = useState(false);
  const [open, setOpen] = useState(false);

  const hasGeo = Boolean(
    geoSettings?.geo_state || geoSettings?.geo_city || geoSettings?.geo_zip,
  );
  const isMutating = updateGeo.isPending || clearGeo.isPending;

  useEffect(() => {
    if (open && geoSettings) {
      setLocalState(geoSettings.geo_state ?? "");
      setLocalCity(geoSettings.geo_city ?? "");
      setLocalZip(geoSettings.geo_zip ?? "");
      setRadius(geoSettings.geo_radius_miles?.toString() ?? "");
    }
  }, [open, geoSettings]);

  const hasAnyLocation = Boolean(localState || localCity || localZip);
  const radiusNum = parseFloat(radius);
  const canSave = hasAnyLocation || (!isNaN(radiusNum) && radiusNum > 0);

  function handleSave() {
    if (!canSave) return;
    updateGeo.mutate(
      {
        geo_state: localState || undefined,
        geo_city: localCity || undefined,
        geo_zip: localZip || undefined,
        geo_radius_miles: radiusNum,
      },
      { onSuccess: () => setOpen(false) },
    );
  }

  function handleClear() {
    clearGeo.mutate(undefined, {
      onSuccess: () => {
        setLocalState("");
        setLocalCity("");
        setLocalZip("");
        setRadius("");
        setOpen(false);
      },
    });
  }

  const selectedStateLabel = localState
    ? US_STATES.find((s) => s.value === localState)?.label
    : undefined;

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          size="default"
          className={`gap-2 bg-white ${
            hasGeo
              ? "text-[#49D390] hover:bg-green-50 hover:text-[#3ab87a]"
              : ""
          }`}
        >
          <MapPin className={`h-4 w-4 ${hasGeo ? "text-[#49D390]" : ""}`} />
          {isLoading ? "Loading..." : hasGeo ? "Location Set" : "Set Location"}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-72 p-0 bg-white" align="start">
        <div className="flex items-center justify-between px-3 py-2.5">
          <span className="text-sm font-medium">Geo Settings</span>
          {hasGeo && (
            <Button
              variant="ghost"
              size="sm"
              onClick={handleClear}
              disabled={isMutating}
              className="h-7 px-2 text-xs text-muted-foreground hover:text-foreground cursor-pointer"
            >
              {clearGeo.isPending ? (
                <Loader2 className="h-3 w-3 mr-1 animate-spin" />
              ) : (
                <X className="h-3 w-3 mr-1" />
              )}
              Clear
            </Button>
          )}
        </div>
        <Separator />
        <div className="p-3 space-y-3">
          {/* State */}
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">State</label>
            <Popover open={stateOpen} onOpenChange={setStateOpen}>
              <PopoverTrigger asChild>
                <Button
                  variant="outline"
                  role="combobox"
                  aria-expanded={stateOpen}
                  className="w-full justify-between h-10 bg-white font-normal cursor-pointer"
                  disabled={isMutating}
                >
                  {selectedStateLabel ?? "Select state..."}
                  <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
                </Button>
              </PopoverTrigger>
              <PopoverContent className="w-[calc(theme(spacing.72)-theme(spacing.6))] p-0 bg-white" align="start">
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
                              localState === s.value ? "opacity-100" : "opacity-0",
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
              className="h-10 bg-white"
              disabled={isMutating}
            />
          </div>

          {/* ZIP */}
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">ZIP Code</label>
            <Input
              placeholder="Enter ZIP code"
              value={localZip}
              onChange={(e) => setLocalZip(e.target.value)}
              className="h-10 bg-white"
              disabled={isMutating}
            />
          </div>

          {/* Radius */}
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">Radius (miles)</label>
            <Input
              type="number"
              placeholder="e.g. 50"
              min={1}
              value={radius}
              onChange={(e) => setRadius(e.target.value)}
              className="h-10 bg-white"
              disabled={isMutating}
            />
          </div>

          <Button
            size="sm"
            onClick={handleSave}
            disabled={isMutating || !canSave}
            className="w-full"
          >
            {updateGeo.isPending && (
              <Loader2 className="h-3 w-3 mr-1 animate-spin" />
            )}
            Save
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}
