"use client";

import { Skeleton } from "@/components/ui/skeleton";
import { buildNameSyncKey } from "@/hooks/use-salesforce";
import { resolveProspectContacts, normalizePhoneNumber } from "@/lib/utils";
import type { ProspectData } from "@/types/api";
import type { SalesforceSyncEntry } from "@/types/salesforce";
import {
  AllCommunityModule,
  ModuleRegistry,
  themeQuartz,
  type CellMouseOutEvent,
  type CellMouseOverEvent,
  type ColDef,
  type ColumnVisibleEvent,
  type GridApi,
  type GridReadyEvent,
  type RowClickedEvent,
  type RowSelectionOptions,
  type SelectionChangedEvent,
} from "ag-grid-community";
import { AgGridReact } from "ag-grid-react";
import { useCallback, useEffect, useMemo, useRef } from "react";
import {
  EmailCellRenderer,
  HiringCellRenderer,
  NameCellRenderer,
  PhoneCellRenderer,
  RevenueCellRenderer,
  ScoreCellRenderer,
  WebsiteCellRenderer,
} from "./cell-renderers";
import type { LeadScoringGridContext } from "./lead-scoring-grid";

// Register AG Grid modules
ModuleRegistry.registerModules([AllCommunityModule]);

// Custom theme matching the dashboard design
const customTheme = themeQuartz.withParams({
  accentColor: "#6366f1",
  borderRadius: 8,
  headerBackgroundColor: "#fafafa",
  headerTextColor: "#71717a",
  foregroundColor: "#18181b",
  borderColor: "#e4e4e7",
  rowHoverColor: "#f4f4f5",
});

interface B2BLeadScoringGridProps {
  prospects: ProspectData[];
  isLoading?: boolean;
  onViewDetails: (prospect: ProspectData) => void;
  quickFilterText?: string;
  onSelectionChange?: (selectedRows: ProspectData[]) => void;
  isDetailPanelOpen?: boolean;
  onGridApiReady?: (api: GridApi<ProspectData>) => void;
  onHiddenColumnsChange?: (count: number) => void;
  salesforceSyncMap?: Map<string, SalesforceSyncEntry>;
}

/** Columns at displayed positions 1–3 (0 = checkbox pinned) trigger the View hover */
function isHoverTargetColumn(
  event: CellMouseOverEvent<ProspectData> | CellMouseOutEvent<ProspectData>
): boolean {
  const displayedColumns = event.api.getAllDisplayedColumns();
  const colIndex = displayedColumns.indexOf(event.column);
  return colIndex >= 1 && colIndex <= 3;
}

export function B2BLeadScoringGrid({
  prospects,
  isLoading,
  onViewDetails,
  quickFilterText,
  onSelectionChange,
  isDetailPanelOpen,
  onGridApiReady,
  onHiddenColumnsChange,
  salesforceSyncMap,
}: B2BLeadScoringGridProps) {
  const gridRef = useRef<AgGridReact<ProspectData>>(null);
  const gridApiRef = useRef<GridApi<ProspectData> | null>(null);
  const hoverRafRef = useRef<{ id: number; rowEl: Element } | null>(null);
  const onViewDetailsRef = useRef(onViewDetails);
  useEffect(() => {
    onViewDetailsRef.current = onViewDetails;
  }, [onViewDetails]);

  const gridContext = useMemo<LeadScoringGridContext>(
    () => ({
      onViewDetails: (prospect: ProspectData) =>
        onViewDetailsRef.current(prospect),
    }),
    []
  );

  const rowSelection = useMemo<RowSelectionOptions<ProspectData>>(
    () => ({
      mode: "multiRow",
      selectAll: "filtered",
      enableClickSelection: false,
    }),
    []
  );

  const selectionColumnDef = useMemo(
    () => ({
      width: 50,
      pinned: "left" as const,
      sortable: false,
      resizable: false,
    }),
    []
  );

  const onGridReady = useCallback(
    (params: GridReadyEvent<ProspectData>) => {
      gridApiRef.current = params.api;
      onGridApiReady?.(params.api);
    },
    [onGridApiReady]
  );

  const onColumnVisible = useCallback(
    (event: ColumnVisibleEvent<ProspectData>) => {
      const allColumns = event.api.getColumns() ?? [];
      const hiddenCount = allColumns.filter((col) => {
        const def = col.getColDef();
        if (def.checkboxSelection) return false;
        return !col.isVisible();
      }).length;
      onHiddenColumnsChange?.(hiddenCount);
    },
    [onHiddenColumnsChange]
  );

  const onSelectionChanged = useCallback(
    (event: SelectionChangedEvent<ProspectData>) => {
      if (onSelectionChange) {
        const selectedRows = event.api.getSelectedRows();
        onSelectionChange(selectedRows);
      }
    },
    [onSelectionChange]
  );

  const onCellMouseOver = useCallback(
    (event: CellMouseOverEvent<ProspectData>) => {
      if (!isHoverTargetColumn(event)) return;
      const rowEl =
        event.event?.target instanceof HTMLElement
          ? event.event.target.closest(".ag-row")
          : null;
      if (!rowEl) return;

      if (hoverRafRef.current && hoverRafRef.current.rowEl === rowEl) {
        cancelAnimationFrame(hoverRafRef.current.id);
        hoverRafRef.current = null;
      }

      rowEl.setAttribute("data-hover-target", "true");
    },
    []
  );

  const onCellMouseOut = useCallback(
    (event: CellMouseOutEvent<ProspectData>) => {
      if (!isHoverTargetColumn(event)) return;
      const rowEl =
        event.event?.target instanceof HTMLElement
          ? event.event.target.closest(".ag-row")
          : null;
      if (!rowEl) return;

      const rafId = requestAnimationFrame(() => {
        rowEl.removeAttribute("data-hover-target");
        hoverRafRef.current = null;
      });
      hoverRafRef.current = { id: rafId, rowEl };
    },
    []
  );

  const onRowClicked = useCallback(
    (event: RowClickedEvent<ProspectData>) => {
      if (!isDetailPanelOpen || !event.data) return;
      const target = event.event?.target as HTMLElement | undefined;
      if (target?.closest(".ag-selection-checkbox")) return;
      onViewDetailsRef.current(event.data);
    },
    [isDetailPanelOpen]
  );

  const columnDefs = useMemo<ColDef<ProspectData>[]>(
    () => [
      {
        headerName: "Company",
        valueGetter: (p) => {
          if (!p.data) return "";
          return p.data.company_name || "Unknown Company";
        },
        cellRenderer: NameCellRenderer,
        flex: 1.5,
        minWidth: 220,
      },
      {
        headerName: "Industry",
        valueGetter: (p) => {
          if (!p.data) return "";
          const industry = p.data.industry as
            | { industry_name?: string; industry_primary?: string }
            | null
            | undefined;
          return industry?.industry_name ?? industry?.industry_primary ?? "";
        },
        flex: 0.8,
        minWidth: 120,
        cellStyle: { display: "flex", alignItems: "center" },
      },
      {
        headerName: "Revenue",
        valueGetter: (p) => {
          if (!p.data) return "";
          const funding = p.data.funding as
            | { revenue_range?: string }
            | null
            | undefined;
          return funding?.revenue_range ?? "";
        },
        cellRenderer: RevenueCellRenderer,
        flex: 0.8,
        minWidth: 120,
      },
      {
        headerName: "Location",
        valueGetter: (p) => {
          if (!p.data) return "";
          const parts = [p.data.city, p.data.state].filter(Boolean);
          return parts.join(", ");
        },
        flex: 0.8,
        minWidth: 130,
        cellStyle: { display: "flex", alignItems: "center" },
      },
      {
        headerName: "Website",
        field: "website",
        cellRenderer: WebsiteCellRenderer,
        flex: 1,
        minWidth: 150,
      },
      {
        headerName: "Hiring",
        valueGetter: (p) => {
          if (!p.data) return null;
          const hiring = p.data.hiring as
            | { hiring_active?: boolean }
            | null
            | undefined;
          return hiring?.hiring_active ?? null;
        },
        cellRenderer: HiringCellRenderer,
        flex: 0.5,
        minWidth: 80,
      },
      {
        headerName: "Category",
        field: "category",
        flex: 0.8,
        minWidth: 120,
        cellStyle: { display: "flex", alignItems: "center" },
      },
      {
        headerName: "Audience",
        field: "persona",
        flex: 0.8,
        minWidth: 120,
        cellStyle: { display: "flex", alignItems: "center" },
      },
      {
        headerName: "Email",
        field: "email",
        cellRenderer: EmailCellRenderer,
        flex: 1.3,
        minWidth: 200,
      },
      {
        headerName: "Phone",
        valueGetter: (p) => {
          if (!p.data) return "";
          const { phones } = resolveProspectContacts(p.data);
          return phones[0] ?? "";
        },
        cellRenderer: PhoneCellRenderer,
        flex: 0.9,
        minWidth: 140,
      },
      {
        headerName: "Lead Score",
        field: "best_segment_score",
        cellRenderer: ScoreCellRenderer,
        sort: "desc",
        width: 110,
        maxWidth: 120,
      },
      {
        headerName: "SF Sync",
        colId: "sf_sync",
        hide: true,
        valueGetter: (params) => {
          if (!params.data || !salesforceSyncMap) return null;
          const prospect = params.data;
          const contacts = resolveProspectContacts(prospect);
          const primaryEmail = contacts.emails[0]?.toLowerCase();
          const primaryPhone = normalizePhoneNumber(contacts.phones[0] ?? "");

          const syncKey =
            primaryEmail ||
            primaryPhone ||
            buildNameSyncKey(
              prospect.last_name,
              prospect.first_name,
              prospect.company_name
            );
          const entry = salesforceSyncMap.get(syncKey);
          return entry ? entry.syncDate : null;
        },
        valueFormatter: (params) => {
          if (!params.value) return "";
          return new Date(params.value).toLocaleDateString("en-US", {
            month: "short",
            day: "numeric",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
          });
        },
        cellStyle: { display: "flex", alignItems: "center" },
        flex: 0.9,
        minWidth: 150,
      },
    ],
    [salesforceSyncMap]
  );

  const defaultColDef = useMemo<ColDef<ProspectData>>(
    () => ({
      sortable: true,
      resizable: true,
      filter: true,
    }),
    []
  );

  if (isLoading) {
    return (
      <div className="h-full border rounded-md bg-white overflow-hidden">
        <div className="bg-zinc-50 border-b px-4 py-3 flex gap-4">
          <Skeleton className="h-5 w-5" />
          <Skeleton className="h-5 w-24" />
          <Skeleton className="h-5 w-24" />
          <Skeleton className="h-5 w-32" />
          <Skeleton className="h-5 w-40" />
          <Skeleton className="h-5 w-28" />
          <Skeleton className="h-5 w-24" />
          <Skeleton className="h-5 w-20" />
        </div>
        <div className="divide-y">
          {[...Array(8)].map((_, i) => (
            <div key={i} className="flex items-center gap-4 px-4 py-4">
              <Skeleton className="h-5 w-5" />
              <div className="flex items-center gap-3 flex-1">
                <Skeleton className="h-9 w-9 rounded-full" />
                <Skeleton className="h-5 w-32" />
              </div>
              <Skeleton className="h-5 w-24" />
              <Skeleton className="h-5 w-32" />
              <Skeleton className="h-5 w-40" />
              <Skeleton className="h-5 w-28" />
              <Skeleton className="h-7 w-24 rounded-md" />
              <Skeleton className="h-8 w-16" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (prospects.length === 0) {
    return (
      <div className="h-full border rounded-md bg-white flex items-center justify-center">
        <div className="text-center py-16 text-muted-foreground">
          <p className="text-lg">No prospects found</p>
          <p className="text-sm mt-1">
            Try adjusting your search or filter criteria
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full border rounded-md bg-white overflow-hidden">
      <AgGridReact<ProspectData>
        ref={gridRef}
        rowData={prospects}
        getRowId={(params) => String(params.data.id)}
        columnDefs={columnDefs}
        defaultColDef={defaultColDef}
        context={gridContext}
        theme={customTheme}
        rowHeight={56}
        headerHeight={48}
        pagination={true}
        paginationPageSize={50}
        paginationPageSizeSelector={[10, 25, 50, 100]}
        rowSelection={rowSelection}
        selectionColumnDef={selectionColumnDef}
        quickFilterText={quickFilterText}
        onGridReady={onGridReady}
        onSelectionChanged={onSelectionChanged}
        onCellMouseOver={onCellMouseOver}
        onCellMouseOut={onCellMouseOut}
        onRowClicked={onRowClicked}
        onColumnVisible={onColumnVisible}
        animateRows={true}
        suppressCellFocus={true}
      />
    </div>
  );
}
