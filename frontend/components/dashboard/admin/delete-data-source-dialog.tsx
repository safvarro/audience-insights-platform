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
import { useDeleteDataSource } from "@/hooks/use-admin-data";
import { Loader2 } from "lucide-react";

interface DeleteDataSourceDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  dataSource: DataSourceItem | null;
}

export default function DeleteDataSourceDialog({
  open,
  onOpenChange,
  dataSource,
}: DeleteDataSourceDialogProps) {
  const deleteMutation = useDeleteDataSource();

  const handleDelete = () => {
    if (!dataSource) return;
    deleteMutation.mutate(dataSource.id, {
      onSuccess: () => onOpenChange(false),
    });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete Data Source</DialogTitle>
          <DialogDescription>
            Are you sure you want to delete{" "}
            <strong>{dataSource?.display_name || dataSource?.name}</strong>? This
            action cannot be undone.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={deleteMutation.isPending}
          >
            Cancel
          </Button>
          <Button
            variant="destructive"
            onClick={handleDelete}
            disabled={deleteMutation.isPending}
          >
            {deleteMutation.isPending && (
              <Loader2 className="h-4 w-4 animate-spin" />
            )}
            Delete
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
