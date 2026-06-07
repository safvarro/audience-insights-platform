"use client";

import { useState, useCallback, useEffect, useMemo } from "react";
import { AlertCircle, Check, ChevronDown, ChevronUp, ChevronsUpDown, Loader2, MapPin, Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { PipelineStepper } from "@/components/ui/pipeline-stepper";
import type { PipelineStep } from "@/components/ui/pipeline-stepper";
import { useCategories, usePersonasData } from "@/hooks/use-audience-data";
import { useSourceLeadsWithAutoPush } from "@/hooks/use-source-leads-with-auto-push";
import { useSimulatedSteps } from "@/hooks/use-simulated-steps";
import {
  useGeoSettings,
  useUpdateGeoSettings,
  useClearGeoSettings,
} from "@/hooks/use-geo-settings";
import { US_STATES } from "./location-groups-filter";
import { cn } from "@/lib/utils";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import type { SalesforcePushResponse } from "@/types/salesforce";

const SOURCE_LEADS_STEPS: PipelineStep[] = [
  { label: "Searching lead databases", description: "Finding matching profiles" },
  { label: "Scoring & ranking leads", description: "Applying AI scoring model" },
  { label: "Generating prospect cards", description: "Building lead profiles with contact info" },
];

// Simulated progress runs ~3 min so it lines up with typical backend duration
// and caps at 85% until the real job reports "done", at which point we jump
// to 100%. Longer backend runs still look plausibly "in progress".
const SIMULATED_TOTAL_MS = 180_000;

interface SourceLeadsDialogProps {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}

export function SourceLeadsDialog({
  open: externalOpen,
  onOpenChange: externalOnOpenChange,
}: SourceLeadsDialogProps = {}) {
  const [internalOpen, setInternalOpen] = useState(false);
  const isControlled = externalOpen !== undefined;
  const open = isControlled ? externalOpen : internalOpen;
  const setOpen = isControlled ? externalOnOpenChange! : setInternalOpen;
  const [selectedCategory, setSelectedCategory] = useState<string>("");
  const [selectedPersona, setSelectedPersona] = useState<string>("");
  const [showSkipped, setShowSkipped] = useState(false);
  const [showLocation, setShowLocation] = useState(false);
  const [localState, setLocalState] = useState("");
  const [localCity, setLocalCity] = useState("");
  const [localZip, setLocalZip] = useState("");
  const [localRadius, setLocalRadius] = useState("");
  const [stateOpen, setStateOpen] = useState(false);

  const {
    progress,
    currentStep,
    phase,
    errorMessage,
    start,
    completeSuccess,
    completeError,
    reset: resetSteps,
  } = useSimulatedSteps({
    totalDuration: SIMULATED_TOTAL_MS,
    maxProgress: 85,
    stepThresholds: [0, 30, 65],
    completionDuration: 800,
  });

  const { data: geoSettings } = useGeoSettings();
  const updateGeo = useUpdateGeoSettings();
  const clearGeo = useClearGeoSettings();

  const hasGeo = Boolean(
    geoSettings?.geo_state || geoSettings?.geo_city || geoSettings?.geo_zip,
  );

  const { data: categoriesData } = useCategories();
  const { data: personasData } = usePersonasData(selectedCategory || null);
  const {
    mutate,
    reset: resetMutation,
    status: jobStatus,
    count: jobCount,
    jobError,
    startError,
    autoPushPhase,
    autoPushResult,
  } = useSourceLeadsWithAutoPush();

  const autoPushPending = autoPushPhase === "pending";
  const autoPushError = autoPushPhase === "error";

  const categories = useMemo(() => {
    if (!categoriesData?.categories) return [];
    return categoriesData.categories.filter((cat) => cat !== "Unknown");
  }, [categoriesData]);

  const personas = useMemo(() => {
    if (!personasData || !Array.isArray(personasData)) return [];
    return personasData.filter((persona) => persona.name !== "Unknown");
  }, [personasData]);

  const reset = useCallback(() => {
    resetSteps();
    setSelectedCategory("");
    setSelectedPersona("");
    setShowSkipped(false);
    setShowLocation(false);
    setLocalState("");
    setLocalCity("");
    setLocalZip("");
    setLocalRadius("");
    resetMutation();
  }, [resetSteps, resetMutation]);

  // Sync geo fields when dialog opens
  useEffect(() => {
    if (open && geoSettings) {
      setLocalState(geoSettings.geo_state ?? "");
      setLocalCity(geoSettings.geo_city ?? "");
      setLocalZip(geoSettings.geo_zip ?? "");
      setLocalRadius(geoSettings.geo_radius_miles?.toString() ?? "");
      setShowLocation(Boolean(geoSettings.geo_state || geoSettings.geo_city || geoSettings.geo_zip));
    }
  }, [open, geoSettings]);

  const handleCategoryChange = useCallback((value: string) => {
    setSelectedCategory(value);
    setSelectedPersona("");
  }, []);

  const getAutoPushMessage = useCallback((result: SalesforcePushResponse): string => {
    const parts: string[] = [];
    if (result.successful > 0)
      parts.push(
        `${result.successful} new ${result.successful === 1 ? "lead" : "leads"} pushed to Salesforce`,
      );
    if (result.enriched > 0) parts.push(`${result.enriched} enriched`);
    if (result.skipped > 0) parts.push(`${result.skipped} skipped`);
    if (result.failed > 0) parts.push(`${result.failed} failed`);
    if (parts.length === 0) return "No new leads were pushed to Salesforce.";
    return parts.join(", ") + ".";
  }, []);

  const selectedStateLabel = localState
    ? US_STATES.find((s) => s.value === localState)?.label
    : undefined;

  const handleSubmit = useCallback(() => {
    if (!selectedCategory || !selectedPersona) return;

    // Save geo settings before sourcing if location fields are filled
    const hasAnyLocation = Boolean(localState || localCity || localZip);
    if (hasAnyLocation) {
      const radiusNum = parseFloat(localRadius);
      updateGeo.mutate({
        geo_state: localState || undefined,
        geo_city: localCity || undefined,
        geo_zip: localZip || undefined,
        geo_radius_miles: !isNaN(radiusNum) && radiusNum > 0 ? radiusNum : 0,
      });
    } else if (hasGeo) {
      // Clear geo if user removed all location fields but had geo before
      clearGeo.mutate();
    }

    start();

    mutate(
      { category: selectedCategory, personaName: selectedPersona },
      {
        onError: (error) => {
          completeError(error.message || "Failed to source new leads");
        },
      },
    );
  }, [selectedCategory, selectedPersona, localState, localCity, localZip, localRadius, hasGeo, mutate, start, completeError, updateGeo, clearGeo]);

  // React to async job status updates from the polling hook.
  useEffect(() => {
    if (!jobStatus) return;
    if (jobStatus === "done") {
      completeSuccess();
    } else if (jobStatus === "error") {
      completeError(jobError || "Sourcing failed");
    }
  }, [jobStatus, jobError, completeSuccess, completeError]);

  useEffect(() => {
    if (startError) {
      completeError(startError.message || "Failed to start sourcing");
    }
  }, [startError, completeError]);

  const successMessage = useMemo(() => {
    if (jobStatus !== "done") return "";
    if (typeof jobCount === "number") {
      return `${jobCount} new ${jobCount === 1 ? "lead" : "leads"} sourced.`;
    }
    return "Your new leads are ready in the grid.";
  }, [jobStatus, jobCount]);

  const handleOpenChange = useCallback(
    (nextOpen: boolean) => {
      if ((phase === "running" || autoPushPending) && !nextOpen) return;
      if (!nextOpen) reset();
      setOpen(nextOpen);
    },
    [phase, autoPushPending, reset, setOpen],
  );

  const handleDone = useCallback(() => {
    reset();
    setOpen(false);
  }, [reset, setOpen]);

  const handleTryAgain = useCallback(() => {
    reset();
  }, [reset]);

  const isRunning = phase === "running";
  const isIdle = phase === "idle";

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      {!isControlled && (
        <DialogTrigger asChild>
          <Button size="sm" variant="outline" className="gap-2">
            <Search className="h-4 w-4" />
            Source Leads
          </Button>
        </DialogTrigger>
      )}
      <DialogContent showCloseButton={!isRunning && !autoPushPending}>
        <DialogHeader>
          <DialogTitle>
            {isIdle ? "Source New Leads" : "Sourcing Leads"}
          </DialogTitle>
          <DialogDescription>
            {isIdle
              ? "Select a category and persona to generate new scored leads."
              : "Generating new leads. This may take a moment."}
          </DialogDescription>
        </DialogHeader>

        {isIdle ? (
          <>
            <div className="grid gap-4 py-2">
              <div className="grid gap-2">
                <label className="text-sm font-medium">Category</label>
                <Select
                  value={selectedCategory}
                  onValueChange={handleCategoryChange}
                >
                  <SelectTrigger className="w-full">
                    <SelectValue placeholder="Select a category" />
                  </SelectTrigger>
                  <SelectContent>
                    {categories.map((cat) => (
                      <SelectItem key={cat} value={cat}>
                        {cat}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="grid gap-2">
                <label className="text-sm font-medium">Persona</label>
                <Select
                  value={selectedPersona}
                  onValueChange={setSelectedPersona}
                  disabled={!selectedCategory || personas.length === 0}
                >
                  <SelectTrigger className="w-full">
                    <SelectValue
                      placeholder={
                        !selectedCategory
                          ? "Select a category first"
                          : "Select a persona"
                      }
                    />
                  </SelectTrigger>
                  <SelectContent>
                    {personas.map((persona) => (
                      <SelectItem key={persona.name} value={persona.name}>
                        {persona.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {/* Location (collapsible) */}
              <Separator />
              <button
                type="button"
                onClick={() => setShowLocation(!showLocation)}
                className="flex items-center justify-between w-full text-sm font-medium py-1 cursor-pointer"
              >
                <span className="flex items-center gap-2">
                  <MapPin className={cn("h-4 w-4", hasGeo ? "text-[#49D390]" : "")} />
                  {hasGeo ? "Location Set" : "Set Location"}
                </span>
                {showLocation ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              </button>

              {showLocation && (
                <div className="space-y-3 pl-6">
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
                      <PopoverContent className="w-full p-0 bg-white" align="start">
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
                  <div>
                    <label className="text-xs text-muted-foreground mb-1.5 block">City</label>
                    <Input
                      placeholder="Enter city name"
                      value={localCity}
                      onChange={(e) => setLocalCity(e.target.value)}
                      className="h-9 bg-white"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-muted-foreground mb-1.5 block">ZIP Code</label>
                    <Input
                      placeholder="Enter ZIP code"
                      value={localZip}
                      onChange={(e) => setLocalZip(e.target.value)}
                      className="h-9 bg-white"
                    />
                  </div>
                  <div>
                    <label className="text-xs text-muted-foreground mb-1.5 block">Radius (miles)</label>
                    <Input
                      type="number"
                      placeholder="e.g. 50"
                      min={1}
                      value={localRadius}
                      onChange={(e) => setLocalRadius(e.target.value)}
                      className="h-9 bg-white"
                    />
                  </div>
                </div>
              )}
            </div>
            <DialogFooter>
              <Button
                onClick={handleSubmit}
                disabled={!selectedCategory || !selectedPersona}
                className="gap-2"
              >
                <Search className="h-4 w-4" />
                Source Leads
              </Button>
            </DialogFooter>
          </>
        ) : (
          <>
            <PipelineStepper
              progress={progress}
              currentStep={currentStep}
              status={
                phase === "success"
                  ? "success"
                  : phase === "error"
                    ? "error"
                    : "running"
              }
              errorMessage={errorMessage}
              steps={SOURCE_LEADS_STEPS}
              successMessage={successMessage || "Your new leads are ready in the grid."}
            />

            {/* Auto-push loading state */}
            {autoPushPending && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Pushing new leads to Salesforce...</span>
              </div>
            )}

            {/* Auto-push success result */}
            {autoPushResult && !autoPushError && (
              <>
                <div className="flex items-center gap-2 p-3 bg-green-50 text-green-700 rounded-md text-sm">
                  <Check className="h-4 w-4 shrink-0" />
                  <span>{getAutoPushMessage(autoPushResult)}</span>
                </div>
                {autoPushResult.skipped > 0 && (() => {
                  const skippedResults = autoPushResult.results.filter((r) => r.skipped) ?? [];
                  const skipReasons = skippedResults.reduce<Record<string, number>>((acc, r) => {
                    const reason = r.error ?? "Unknown reason";
                    acc[reason] = (acc[reason] ?? 0) + 1;
                    return acc;
                  }, {});
                  return (
                    <div className="space-y-2">
                      <button
                        onClick={() => setShowSkipped(!showSkipped)}
                        className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
                      >
                        {showSkipped ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                        {autoPushResult.skipped} skipped lead{autoPushResult.skipped === 1 ? "" : "s"}
                      </button>
                      {showSkipped && (
                        <div className="text-xs text-muted-foreground border rounded-md p-2 space-y-1">
                          {Object.entries(skipReasons).map(([reason, count]) => (
                            <p key={reason}>{reason} ({count})</p>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })()}
                {autoPushResult.customFieldsWarning && (
                  <div className="flex items-start gap-2 p-3 bg-amber-50 text-amber-700 rounded-md text-sm">
                    <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>{autoPushResult.customFieldsWarning}</span>
                  </div>
                )}
              </>
            )}

            {/* Auto-push error state */}
            {autoPushError && (
              <div className="flex items-center gap-2 p-3 bg-red-50 text-red-700 rounded-md text-sm">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>Auto-push to Salesforce failed. You can push manually from the grid.</span>
              </div>
            )}

            <DialogFooter>
              {phase === "success" && !autoPushPending && (
                <Button onClick={handleDone}>Done</Button>
              )}
              {phase === "error" && (
                <div className="flex gap-2 w-full sm:w-auto">
                  <Button variant="outline" onClick={handleDone}>
                    Close
                  </Button>
                  <Button onClick={handleTryAgain}>Try Again</Button>
                </div>
              )}
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
