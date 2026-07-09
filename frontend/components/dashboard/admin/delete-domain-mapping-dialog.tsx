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
import { useDeleteDomainMapping } from "@/hooks/use-admin-data";
import { Loader2 } from "lucide-react";

interface DeleteDomainMappingDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  mapping: DomainMappingItem | null;
}

export default function DeleteDomainMappingDialog({
  open,
  onOpenChange,
  mapping,
}: DeleteDomainMappingDialogProps) {
  const deleteMutation = useDeleteDomainMapping();

  const handleDelete = () => {
    if (!mapping) return;
    deleteMutation.mutate(mapping.id, {
      onSuccess: () => onOpenChange(false),
    });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete Domain Mapping</DialogTitle>
          <DialogDescription>
            Are you sure you want to delete the mapping for{" "}
            <strong>{mapping?.domain}</strong>? Users with this email domain
            will no longer be auto-provisioned.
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
