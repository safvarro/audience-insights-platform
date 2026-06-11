"use client";

import { useState, useCallback } from "react";
import { Columns3, Eye, EyeOff, RotateCcw } from "lucide-react";
import type { GridApi } from "ag-grid-community";
import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Separator } from "@/components/ui/separator";
import type { ProspectData } from "@/types/api";

interface ColumnItem {
  colId: string;
  headerName: string;
  visible: boolean;
}

interface ColumnVisibilityPopoverProps {
  gridApi: GridApi<ProspectData> | null;
  hiddenCount: number;
}

export function ColumnVisibilityPopover({
  gridApi,
  hiddenCount,
}: ColumnVisibilityPopoverProps) {
  const [columns, setColumns] = useState<ColumnItem[]>([]);

  const refreshColumns = useCallback(() => {
    if (!gridApi) return;
    const allColumns = gridApi.getColumns() ?? [];
    const items: ColumnItem[] = [];
    for (const col of allColumns) {
      const def = col.getColDef();
      if (def.checkboxSelection) continue;
      items.push({
        colId: col.getColId(),
        headerName: def.headerName ?? col.getColId(),
        visible: col.isVisible(),
      });
    }
    setColumns(items);
  }, [gridApi]);

  const toggleColumn = useCallback(
    (colId: string, currentlyVisible: boolean) => {
      if (!gridApi) return;
      gridApi.setColumnsVisible([colId], !currentlyVisible);
      setColumns((prev) =>
        prev.map((c) =>
          c.colId === colId ? { ...c, visible: !currentlyVisible } : c
        )
      );
    },
    [gridApi]
  );

  const resetAll = useCallback(() => {
    if (!gridApi) return;
    gridApi.resetColumnState();
    refreshColumns();
  }, [gridApi, refreshColumns]);

  return (
    <Popover onOpenChange={(open) => { if (open) refreshColumns(); }}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          disabled={!gridApi}
          className="flex items-center gap-2 h-10 px-3 cursor-pointer bg-white"
        >
          <Columns3 className="h-4 w-4" />
          <span className="hidden lg:inline">Columns</span>
          {hiddenCount > 0 && (
            <span className="inline-flex items-center justify-center h-5 min-w-5 px-1 rounded-full bg-indigo-100 text-indigo-700 text-xs font-medium">
              {hiddenCount}
            </span>
          )}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-56 p-0 bg-white">
        <div className="flex items-center justify-between px-3 py-2.5">
          <span className="text-sm font-medium">Columns</span>
          <Button
            variant="ghost"
            size="sm"
            onClick={resetAll}
            className="h-7 px-2 text-xs text-muted-foreground hover:text-foreground cursor-pointer"
          >
            <RotateCcw className="h-3 w-3 mr-1" />
            Reset
          </Button>
        </div>
        <Separator />
        <div className="py-1 max-h-64 overflow-y-auto">
          {columns.map((col) => (
            <button
              key={col.colId}
              onClick={() => toggleColumn(col.colId, col.visible)}
              className="w-full flex items-center gap-2.5 px-3 py-1.5 text-sm hover:bg-accent transition-colors cursor-pointer"
            >
              {col.visible ? (
                <Eye className="h-4 w-4 text-foreground shrink-0" />
              ) : (
                <EyeOff className="h-4 w-4 text-muted-foreground shrink-0" />
              )}
              <span className={col.visible ? "text-foreground" : "text-muted-foreground"}>
                {col.headerName}
              </span>
            </button>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
}
