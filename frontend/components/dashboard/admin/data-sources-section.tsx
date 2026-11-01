"use client";

import type { DataSourceItem } from "@/app/api/admin/data-sources/route";
import { Button } from "@/components/ui/button";
import { useDataSources } from "@/hooks/use-admin-data";
import { Plus } from "lucide-react";
import { useState } from "react";
import CreateDataSourceDialog from "./create-data-source-dialog";
import DataSourcesTable from "./data-sources-table";
import DeleteDataSourceDialog from "./delete-data-source-dialog";
import DomainMappingsSection from "./domain-mappings-section";

export default function DataSourcesSection() {
  const { data: dataSources, isLoading, error } = useDataSources();
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingDs, setEditingDs] = useState<DataSourceItem | null>(null);
  const [deletingDs, setDeletingDs] = useState<DataSourceItem | null>(null);
  const handleEdit = (ds: DataSourceItem) => {
    setEditingDs(ds);
    setIsCreateOpen(true);
  };

  const handleCloseCreate = (open: boolean) => {
    setIsCreateOpen(open);
    if (!open) setEditingDs(null);
  };

  return (
    <>
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold">Data Sources</h2>
          <p className="text-sm text-muted-foreground">
            Manage available data sources
          </p>
        </div>
        <Button size="sm" onClick={() => setIsCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          New Data Source
        </Button>
      </div>

      {error && (
        <div className="text-destructive text-sm">
          Failed to load data sources. Please try again.
        </div>
      )}

      <DataSourcesTable
        dataSources={dataSources ?? []}
        isLoading={isLoading}
        onEdit={handleEdit}
        onDelete={setDeletingDs}
      />

      <CreateDataSourceDialog
        open={isCreateOpen}
        onOpenChange={handleCloseCreate}
        editingDataSource={editingDs}
      />

      <DeleteDataSourceDialog
        open={!!deletingDs}
        onOpenChange={(open) => {
          if (!open) setDeletingDs(null);
        }}
        dataSource={deletingDs}
      />

      <div className="mt-8" />

      <DomainMappingsSection />
    </>
  );
}
