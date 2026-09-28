"use client";

import type { DomainMappingItem } from "@/app/api/admin/domain-mappings/route";
import { useDomainMappings } from "@/hooks/use-admin-data";
import { Button } from "@/components/ui/button";
import { Plus } from "lucide-react";
import { useState } from "react";
import DomainMappingDialog from "./domain-mapping-dialog";
import DomainMappingsTable from "./domain-mappings-table";
import DeleteDomainMappingDialog from "./delete-domain-mapping-dialog";

export default function DomainMappingsSection() {
  const { data: mappings, isLoading, error } = useDomainMappings();
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingMapping, setEditingMapping] =
    useState<DomainMappingItem | null>(null);
  const [deletingMapping, setDeletingMapping] =
    useState<DomainMappingItem | null>(null);

  const handleEdit = (mapping: DomainMappingItem) => {
    setEditingMapping(mapping);
    setIsCreateOpen(true);
  };

  const handleCloseCreate = (open: boolean) => {
    setIsCreateOpen(open);
    if (!open) setEditingMapping(null);
  };

  return (
    <>
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold">Email Domain Mappings</h2>
          <p className="text-sm text-muted-foreground">
            Auto-assign users to data sources based on email domain
          </p>
        </div>
        <Button size="sm" onClick={() => setIsCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          Add Domain
        </Button>
      </div>

      {error && (
        <div className="text-destructive text-sm">
          Failed to load domain mappings. Please try again.
        </div>
      )}

      <DomainMappingsTable
        mappings={mappings ?? []}
        isLoading={isLoading}
        onEdit={handleEdit}
        onDelete={setDeletingMapping}
      />

      <DomainMappingDialog
        open={isCreateOpen}
        onOpenChange={handleCloseCreate}
        editingMapping={editingMapping}
      />

      <DeleteDomainMappingDialog
        open={!!deletingMapping}
        onOpenChange={(open) => {
          if (!open) setDeletingMapping(null);
        }}
        mapping={deletingMapping}
      />
    </>
  );
}
