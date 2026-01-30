"use client";

import type { DomainMappingItem } from "@/app/api/admin/domain-mappings/route";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useCreateDomainMapping,
  useDataSources,
  useUpdateDomainMapping,
} from "@/hooks/use-admin-data";
import { Loader2 } from "lucide-react";
import { useEffect, useState } from "react";

interface DomainMappingDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editingMapping: DomainMappingItem | null;
}

export default function DomainMappingDialog({
  open,
  onOpenChange,
  editingMapping,
}: DomainMappingDialogProps) {
  const [domain, setDomain] = useState("");
  const [dataSourceName, setDataSourceName] = useState("");
  const [audiencesAccess, setAudiencesAccess] = useState(false);
  const [aiChatAccess, setAiChatAccess] = useState(false);

  const createMutation = useCreateDomainMapping();
  const updateMutation = useUpdateDomainMapping();
  const {
    data: dataSourcesData,
    isLoading: isLoadingDataSources,
    isError: isDataSourcesError,
  } = useDataSources();

  const isPending = createMutation.isPending || updateMutation.isPending;
  const isEditing = !!editingMapping;

  useEffect(() => {
    if (editingMapping) {
      setDomain(editingMapping.domain);
      setDataSourceName(editingMapping.data_source_name);
      setAudiencesAccess(
        editingMapping.default_feature_access?.audiences === true
      );
      setAiChatAccess(
        editingMapping.default_feature_access?.["ai-chat"] === true
      );
    } else {
      setDomain("");
      setDataSourceName("");
      setAudiencesAccess(false);
      setAiChatAccess(false);
    }
  }, [editingMapping, open]);

  const handleDomainChange = (value: string) => {
    // Strip "@" prefix and lowercase
    setDomain(value.replace(/^@/, "").toLowerCase());
  };

  const handleSubmit = () => {
    const featureAccess: Record<string, boolean> = {
      audiences: audiencesAccess,
      "ai-chat": aiChatAccess,
    };

    if (isEditing) {
      updateMutation.mutate(
        {
          id: editingMapping!.id,
          data: {
            data_source_name: dataSourceName,
            default_feature_access: featureAccess,
          },
        },
        { onSuccess: () => onOpenChange(false) }
      );
    } else {
      createMutation.mutate(
        {
          domain: domain.trim(),
          data_source_name: dataSourceName,
          default_feature_access: featureAccess,
        },
        { onSuccess: () => onOpenChange(false) }
      );
    }
  };

  const canSubmit =
    domain.trim().length > 0 &&
    dataSourceName.length > 0 &&
    !isPending &&
    !isLoadingDataSources;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            {isEditing ? "Edit Domain Mapping" : "Add Domain Mapping"}
          </DialogTitle>
          <DialogDescription>
            {isEditing
              ? `Update mapping for ${editingMapping!.domain}`
              : "Map an email domain to a data source for auto-provisioning"}
          </DialogDescription>
        </DialogHeader>

        <div className="flex flex-col gap-4 py-4">
          <div>
            <label className="text-sm font-medium mb-1.5 block">
              Domain <span className="text-destructive">*</span>
            </label>
            <Input
              value={domain}
              onChange={(e) => handleDomainChange(e.target.value)}
              placeholder="e.g. indyeleven.com"
              disabled={isPending || isEditing}
            />
            {isEditing && (
              <p className="text-xs text-muted-foreground mt-1">
                Domain cannot be changed after creation
              </p>
            )}
          </div>

          <div>
            <label className="text-sm font-medium mb-1.5 block">
              Data Source <span className="text-destructive">*</span>
            </label>
            {isLoadingDataSources ? (
              <Skeleton className="h-9 w-full" />
            ) : isDataSourcesError ? (
              <p className="text-sm text-destructive">
                Failed to load data sources.
              </p>
            ) : (
              <Select
                value={dataSourceName}
                onValueChange={setDataSourceName}
                disabled={isPending}
              >
                <SelectTrigger className="w-full">
                  <SelectValue placeholder="Select a data source" />
                </SelectTrigger>
                <SelectContent>
                  {dataSourcesData?.map((ds) => (
                    <SelectItem key={ds.name} value={ds.name}>
                      {ds.display_name || ds.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          </div>

          <div>
            <label className="text-sm font-medium mb-2 block">
              Default Feature Access
            </label>
            <div className="flex items-center justify-between rounded-md border px-3 py-2">
              <span className="text-sm">Audiences</span>
              <button
                type="button"
                role="switch"
                aria-checked={audiencesAccess}
                disabled={isPending}
                onClick={() => setAudiencesAccess(!audiencesAccess)}
                className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full transition-colors duration-200 ease-in-out disabled:opacity-50 ${
                  audiencesAccess ? "bg-primary" : "bg-muted"
                }`}
              >
                <span
                  className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow-sm ring-0 transition duration-200 ease-in-out mt-0.5 ${
                    audiencesAccess
                      ? "translate-x-4 ml-0.5"
                      : "translate-x-0 ml-0.5"
                  }`}
                />
              </button>
            </div>
            <div className="flex items-center justify-between rounded-md border px-3 py-2">
              <span className="text-sm">AI Chat</span>
              <button
                type="button"
                role="switch"
                aria-checked={aiChatAccess}
                disabled={isPending}
                onClick={() => setAiChatAccess(!aiChatAccess)}
                className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full transition-colors duration-200 ease-in-out disabled:opacity-50 ${
                  aiChatAccess ? "bg-primary" : "bg-muted"
                }`}
              >
                <span
                  className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow-sm ring-0 transition duration-200 ease-in-out mt-0.5 ${
                    aiChatAccess
                      ? "translate-x-4 ml-0.5"
                      : "translate-x-0 ml-0.5"
                  }`}
                />
              </button>
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={isPending}
          >
            Cancel
          </Button>
          <Button onClick={handleSubmit} disabled={!canSubmit}>
            {isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            {isEditing ? "Save Changes" : "Add Mapping"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
