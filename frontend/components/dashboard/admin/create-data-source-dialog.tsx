"use client";

import type { DataSourceItem } from "@/app/api/admin/data-sources/route";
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
  useCreateDataSource,
  useUpdateDataSource,
} from "@/hooks/use-admin-data";
import { Loader2 } from "lucide-react";
import { useEffect, useState } from "react";

interface CreateDataSourceDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editingDataSource: DataSourceItem | null;
}

export default function CreateDataSourceDialog({
  open,
  onOpenChange,
  editingDataSource,
}: CreateDataSourceDialogProps) {
  const [name, setName] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [description, setDescription] = useState("");

  const createMutation = useCreateDataSource();
  const updateMutation = useUpdateDataSource();
  const isPending = createMutation.isPending || updateMutation.isPending;
  const isEditing = !!editingDataSource;

  useEffect(() => {
    if (editingDataSource) {
      setName(editingDataSource.name);
      setDisplayName(editingDataSource.display_name || "");
      setDescription(editingDataSource.description || "");
    } else {
      setName("");
      setDisplayName("");
      setDescription("");
    }
  }, [editingDataSource, open]);

  const handleSubmit = () => {
    if (isEditing) {
      updateMutation.mutate(
        {
          id: editingDataSource!.id,
          data: {
            display_name: displayName || undefined,
            description: description || undefined,
          },
        },
        { onSuccess: () => onOpenChange(false) }
      );
    } else {
      createMutation.mutate(
        {
          name,
          display_name: displayName || undefined,
          description: description || undefined,
        },
        { onSuccess: () => onOpenChange(false) }
      );
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            {isEditing ? "Edit Data Source" : "New Data Source"}
          </DialogTitle>
          <DialogDescription>
            {isEditing
              ? `Update ${editingDataSource!.display_name || editingDataSource!.name}`
              : "Create a new data source"}
          </DialogDescription>
        </DialogHeader>

        <div className="flex flex-col gap-4 py-4">
          <div>
            <label className="text-sm font-medium mb-1.5 block">
              Name <span className="text-destructive">*</span>
            </label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. indy-eleven"
              disabled={isPending || isEditing}
            />
            {isEditing && (
              <p className="text-xs text-muted-foreground mt-1">
                Name cannot be changed after creation
              </p>
            )}
          </div>

          <div>
            <label className="text-sm font-medium mb-1.5 block">
              Display Name
            </label>
            <Input
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="e.g. Indy ELEVEN"
              disabled={isPending}
            />
          </div>

          <div>
            <label className="text-sm font-medium mb-1.5 block">
              Description
            </label>
            <Input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional description"
              disabled={isPending}
            />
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
          <Button onClick={handleSubmit} disabled={isPending || (!isEditing && !name.trim())}>
            {isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            {isEditing ? "Save Changes" : "Create"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
