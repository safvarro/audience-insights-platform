"use client";

import {
  B2BLeadDetailPanel,
  B2BLeadScoringGrid,
  BulkActionDialog,
  ColumnVisibilityPopover,
  LeadDetailPanel,
  LeadDetailSheet,
  LeadsActionButtons,
  LeadScoringFilterBar,
  LeadScoringGrid,
} from "@/components/dashboard/lead-scoring";
import { Button } from "@/components/ui/button";
import { useMediaQuery } from "@/hooks/use-media-query";
import { useBulkUpdateProspects, useMultiLocationProspects } from "@/hooks/use-prospects-data";
import type { ProspectFilters } from "@/lib/api";
import { buildNameSyncKey, useSalesforceSyncMap, useSalesforceStatus } from "@/hooks/use-salesforce";
import { resolveProspectContacts, normalizePhoneNumber, formatPhoneNumber } from "@/lib/utils";
import type { ProspectData } from "@/types/api";
import type { GridApi } from "ag-grid-community";
import { Building2, Download, User } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getLeadSourceStyle } from "@/lib/lead-source";
import { driver } from "driver.js";
import { useOnboarding } from "@/hooks/use-onboarding";
import { baseDriverConfig, getLeadsTourSteps } from "@/lib/onboarding";

export default function LeadScoringPage() {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All Categories");
  const [contactStatusFilter, setContactStatusFilter] = useState<"all" | "contacted" | "not_contacted">("all");
  const [selectedProspect, setSelectedProspect] = useState<ProspectData | null>(
    null,
  );
  const [selectedRows, setSelectedRows] = useState<ProspectData[]>([]);
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [gridApi, setGridApi] = useState<GridApi<ProspectData> | null>(null);
  const [hiddenColumnCount, setHiddenColumnCount] = useState(0);
  const [locationGroups, setLocationGroups] = useState<ProspectFilters[]>([]);
  const [entityTypeFilter, setEntityTypeFilter] = useState<"person" | "business">("person");

  const isXlScreen = useMediaQuery("(min-width: 1280px)");

  const { data: prospects, isLoading, error } = useMultiLocationProspects(locationGroups);
  const bulkUpdateMutation = useBulkUpdateProspects();
  const { data: sfStatus } = useSalesforceStatus();
  const isSalesforceConnected = sfStatus?.connected ?? false;
  const { shouldShow: shouldShowOnboarding, markDone: markOnboardingDone } =
    useOnboarding("leads");
  const onboardingTriggered = useRef(false);

  useEffect(() => {
    if (
      !shouldShowOnboarding ||
      onboardingTriggered.current ||
      isLoading ||
      !prospects ||
      prospects.length === 0
    ) {
      return;
    }

    const timeout = setTimeout(() => {
      onboardingTriggered.current = true;

      const steps = getLeadsTourSteps(prospects.length);

      const driverObj = driver({
        ...baseDriverConfig,
        steps,
        onDestroyStarted: () => {
          markOnboardingDone();
          driverObj.destroy();
        },
      });

      driverObj.drive();
    }, 500);

    return () => clearTimeout(timeout);
  }, [shouldShowOnboarding, isLoading, prospects, markOnboardingDone]);

  useEffect(() => {
    setSelectedRows([]);
    setSelectedProspect(null);
  }, [entityTypeFilter]);

  const salesforceSyncMap = useSalesforceSyncMap();

  const hasBothTypes = useMemo(() => {
    if (!prospects || prospects.length === 0) return false;
    const hasPerson = prospects.some((p) => p.entity_type === "person" || !p.entity_type);
    const hasBusiness = prospects.some((p) => p.entity_type === "business");
    return hasPerson && hasBusiness;
  }, [prospects]);

  const isB2B = useMemo(() => {
    if (!hasBothTypes) {
      return prospects?.some((p) => p.entity_type === "business") ?? false;
    }
    return entityTypeFilter === "business";
  }, [hasBothTypes, entityTypeFilter, prospects]);

  const filteredProspects = useMemo(() => {
    if (!prospects) return [];

    let filtered = [...prospects];

    // Filter by entity type
    filtered = filtered.filter((p) =>
      isB2B
        ? p.entity_type === "business"
        : p.entity_type === "person" || !p.entity_type
    );

    // Filter by category only (search is handled by AG Grid quickFilter)
    if (selectedCategory !== "All Categories") {
      filtered = filtered.filter((p) => p.category === selectedCategory);
    }

    // Filter by contact status
    if (contactStatusFilter === "contacted") {
      filtered = filtered.filter((p) => p.is_contacted === true);
    } else if (contactStatusFilter === "not_contacted") {
      filtered = filtered.filter((p) => !p.is_contacted);
    }

    return filtered;
  }, [prospects, selectedCategory, contactStatusFilter, isB2B]);

  const pushableProspectIds = useMemo(() => {
    const source = selectedRows.length > 0 ? selectedRows : filteredProspects;
    if (!salesforceSyncMap) return source.map((p) => p.id);
    return source
      .filter((p) => {
        const contacts = resolveProspectContacts(p);
        const primaryEmail = contacts.emails[0]?.toLowerCase();
        const primaryPhone = normalizePhoneNumber(contacts.phones[0]);

        // Use email if available, otherwise phone, otherwise name-based key
        const syncKey = primaryEmail
          || primaryPhone
          || buildNameSyncKey(p.last_name, p.first_name, p.company_name);
        return !salesforceSyncMap.has(syncKey);
      })
      .map((p) => p.id);
  }, [selectedRows, filteredProspects, salesforceSyncMap]);

  const selectedSalesforceIds = useMemo(() => {
    if (!salesforceSyncMap || selectedRows.length === 0) return [];
    const ids: string[] = [];
    for (const row of selectedRows) {
      const contacts = resolveProspectContacts(row);
      const primaryEmail = contacts.emails[0]?.toLowerCase();
      const primaryPhone = normalizePhoneNumber(contacts.phones[0]);

      // Use email if available, otherwise phone, otherwise name-based key
      const syncKey = primaryEmail
        || primaryPhone
        || buildNameSyncKey(row.last_name, row.first_name, row.company_name);
      const entry = salesforceSyncMap.get(syncKey);
      if (entry) ids.push(entry.salesforceId);
    }
    return ids;
  }, [selectedRows, salesforceSyncMap]);

  const handleExport = () => {
    // Priority: selected rows > grid-filtered rows > filteredProspects fallback
    const dataToExport: ProspectData[] = [];
    if (selectedRows.length > 0) {
      dataToExport.push(...selectedRows);
    } else if (gridApi) {
      gridApi.forEachNodeAfterFilterAndSort((node) => {
        if (node.data) dataToExport.push(node.data);
      });
    } else {
      dataToExport.push(...filteredProspects);
    }

    if (dataToExport.length === 0) return;

    const b2bHeaders = [
      "ID", "Company", "Industry", "Revenue", "Funding Stage", "Hiring",
      "Website", "Category", "Persona", "Score",
      "Email 1", "Email 2", "Email 3",
      "Phone 1", "Phone 2", "Phone 3",
      "City", "State", "Zip", "County",
      "Lead Source", "Contacted", "Created At",
    ];

    const b2cHeaders = [
      "ID",
      "First Name",
      "Last Name",
      "Title",
      "Company",
      "Category",
      "Persona",
      "Score",
      "Email 1",
      "Email 2",
      "Email 3",
      "Phone 1",
      "Phone 2",
      "Phone 3",
      "City",
      "State",
      "Zip",
      "County",
      "Recommended Approach (Message Flow)",
      "Purchase Motivations",
      "Likely Objections",
      "Lead Source",
      "Contacted",
      "Created At",
    ];

    const headers = isB2B ? b2bHeaders : b2cHeaders;

    const rows = dataToExport.map((p) => {
      const { emails, phones } = resolveProspectContacts(p);

      // Shared contact columns
      const contactCols = [
        emails[0] || "",
        emails[1] || "",
        emails[2] || "",
        phones[0] ? formatPhoneNumber(phones[0]) : "",
        phones[1] ? formatPhoneNumber(phones[1]) : "",
        phones[2] ? formatPhoneNumber(phones[2]) : "",
      ];

      // Shared geo columns
      const geoCols = [
        p.city || "",
        p.state || "",
        p.zip || "",
        p.county || "",
      ];

      // Shared trailing columns
      const trailingCols = [
        getLeadSourceStyle(p.lead_source).label,
        p.is_contacted ? "Yes" : "No",
        p.created_at || "",
      ];

      if (isB2B) {
        const industry = p.industry as Record<string, unknown> | null;
        const funding = p.funding as Record<string, unknown> | null;
        const hiring = p.hiring as Record<string, unknown> | null;

        const industryName = String(industry?.industry_name ?? industry?.industry_primary ?? "");
        const revenue = String(funding?.revenue_range ?? "").replace(/_/g, " ");
        const fundingStage = String(funding?.funding_stage ?? "").replace(/_/g, " ");
        const hiringActive = hiring?.hiring_active === true ? "Yes" : "No";

        return [
          p.id,
          p.company_name || "",
          industryName,
          revenue,
          fundingStage,
          hiringActive,
          p.website || "",
          p.category,
          p.persona || "",
          p.best_segment_score,
          ...contactCols,
          ...geoCols,
          ...trailingCols,
        ];
      }

      return [
        p.id,
        p.first_name,
        p.last_name,
        p.title,
        p.company_name,
        p.category,
        p.persona || "",
        p.best_segment_score,
        ...contactCols,
        ...geoCols,
        p.messaging_flow?.message_flow?.map((s) => `${s.stage}: ${s.description}`).join("; ") || "",
        p.messaging_flow?.purchase_motivations?.map((m) => `${m.motivation} (${m.percentage}%)`).join("; ") || "",
        p.messaging_flow?.likely_objections?.map((o) => `${o.objection} (${o.percentage}%)`).join("; ") || "",
        ...trailingCols,
      ];
    });

    const csvContent = [
      headers.join(","),
      ...rows.map((row) =>
        row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(","),
      ),
    ].join("\n");

    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `leads-export-${new Date().toISOString().split("T")[0]}.csv`;
    link.click();
    URL.revokeObjectURL(link.href);
  };

  const handleViewDetails = useCallback((prospect: ProspectData) => {
    setSelectedProspect(prospect);
  }, []);

  const handleCloseDialog = () => {
    setSelectedProspect(null);
  };

  const handleSelectionChange = useCallback((rows: ProspectData[]) => {
    setSelectedRows(rows);
  }, []);

  const handleMarkContacted = useCallback(() => {
    if (selectedRows.length === 0) return;

    bulkUpdateMutation.mutate(
      {
        prospectIds: selectedRows.map((row) => row.id),
        action: "mark_contacted",
      },
      {
        onSuccess: () => {
          setSelectedRows([]);
        },
      }
    );
  }, [selectedRows, bulkUpdateMutation]);

  const handleMarkNotContacted = useCallback(() => {
    if (selectedRows.length === 0) return;

    bulkUpdateMutation.mutate(
      {
        prospectIds: selectedRows.map((row) => row.id),
        action: "unmark_contacted",
      },
      {
        onSuccess: () => {
          setSelectedRows([]);
        },
      }
    );
  }, [selectedRows, bulkUpdateMutation]);

  const handleDelete = useCallback(() => {
    setShowDeleteDialog(true);
  }, []);

  const handleConfirmDelete = useCallback(() => {
    if (selectedRows.length === 0) return;

    bulkUpdateMutation.mutate(
      {
        prospectIds: selectedRows.map((row) => row.id),
        action: "delete",
      },
      {
        onSuccess: () => {
          setSelectedRows([]);
          setShowDeleteDialog(false);
        },
      }
    );
  }, [selectedRows, bulkUpdateMutation]);

  if (error) {
    return (
      <div className="px-4 py-8">
        <div className="p-6 bg-red-50 border border-red-200 rounded-md text-red-700">
          <p className="font-medium">Error loading prospects</p>
          <p className="text-sm mt-2">
            {error instanceof Error
              ? error.message
              : "An unexpected error occurred"}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-screen px-4 xl:px-6 2xl:px-8 py-4 xl:py-6">
      {/* Header Section */}
      <div className="mb-3 xl:mb-4 flex items-start justify-between">
        <div>
          <h1 className="text-2xl 2xl:text-3xl font-semibold">Leads</h1>
          <p className="text-muted-foreground mt-1">
            AI-powered prospect scoring with personalized messaging
            recommendations
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-2" data-onboarding="leads-source-score">
            <LeadsActionButtons
              selectedProspectIds={selectedRows.map((row) => row.id)}
              pushableProspectIds={pushableProspectIds}
              selectedSalesforceIds={selectedSalesforceIds}
            />
          </div>
          <Button variant="outline" size="default" className="gap-2 bg-white" onClick={handleExport} disabled={filteredProspects.length === 0}>
            <Download className="h-4 w-4" />
            {selectedRows.length > 0 ? `Export ${selectedRows.length} Selected` : "Export CSV"}
          </Button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="mb-4" data-onboarding="leads-filters">
        <LeadScoringFilterBar
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          selectedCategory={selectedCategory}
          onCategoryChange={setSelectedCategory}
          contactStatusFilter={contactStatusFilter}
          onContactStatusChange={setContactStatusFilter}
          selectedCount={selectedRows.length}
          onMarkContacted={handleMarkContacted}
          onMarkNotContacted={handleMarkNotContacted}
          onDelete={handleDelete}
          isBulkActionLoading={bulkUpdateMutation.isPending}
          hasContactedSelected={selectedRows.some((row) => row.is_contacted === true)}
          hasUncontactedSelected={selectedRows.some((row) => !row.is_contacted)}
          locationGroups={locationGroups}
          onLocationGroupsChange={setLocationGroups}
          columnVisibilitySlot={
            <ColumnVisibilityPopover gridApi={gridApi} hiddenCount={hiddenColumnCount} />
          }
          entityTypeSlot={
            hasBothTypes ? (
              <div className="flex items-center bg-muted rounded-lg p-1 gap-0.5 flex-shrink-0 h-10">
                <button
                  onClick={() => setEntityTypeFilter("person")}
                  className={`flex items-center gap-1.5 px-3 h-full rounded-md text-xs font-medium transition-colors ${
                    !isB2B
                      ? "bg-white text-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <User className="h-3.5 w-3.5" /> People
                </button>
                <button
                  onClick={() => setEntityTypeFilter("business")}
                  className={`flex items-center gap-1.5 px-3 h-full rounded-md text-xs font-medium transition-colors ${
                    isB2B
                      ? "bg-white text-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <Building2 className="h-3.5 w-3.5" /> Business
                </button>
              </div>
            ) : undefined
          }
        />
      </div>

      {/* Main Content Area - Split Layout */}
      <div className="flex-1 min-h-0 flex gap-2 xl:gap-3 2xl:gap-4">
        {/* Grid - shrinks when panel opens */}
        <div className="flex-1 min-w-0 transition-all duration-300" data-onboarding="leads-grid">
          {isB2B ? (
            <B2BLeadScoringGrid
              prospects={filteredProspects}
              isLoading={isLoading}
              onViewDetails={handleViewDetails}
              quickFilterText={searchQuery}
              onSelectionChange={handleSelectionChange}
              isDetailPanelOpen={selectedProspect !== null && isXlScreen}
              onGridApiReady={setGridApi}
              onHiddenColumnsChange={setHiddenColumnCount}
              salesforceSyncMap={salesforceSyncMap}
            />
          ) : (
            <LeadScoringGrid
              prospects={filteredProspects}
              isLoading={isLoading}
              onViewDetails={handleViewDetails}
              quickFilterText={searchQuery}
              onSelectionChange={handleSelectionChange}
              isDetailPanelOpen={selectedProspect !== null && isXlScreen}
              onGridApiReady={setGridApi}
              onHiddenColumnsChange={setHiddenColumnCount}
              salesforceSyncMap={salesforceSyncMap}
            />
          )}
        </div>

        {/* Detail Panel - inline at xl+, sheet overlay below xl */}
        {selectedProspect && isXlScreen && (
          isB2B ? (
            <B2BLeadDetailPanel
              prospect={selectedProspect}
              onClose={handleCloseDialog}
              isSalesforceConnected={isSalesforceConnected}
            />
          ) : (
            <LeadDetailPanel
              prospect={selectedProspect}
              onClose={handleCloseDialog}
              isSalesforceConnected={isSalesforceConnected}
            />
          )
        )}
        <LeadDetailSheet
          prospect={selectedProspect}
          open={!!selectedProspect && !isXlScreen}
          onOpenChange={(open) => { if (!open) handleCloseDialog(); }}
          isSalesforceConnected={isSalesforceConnected}
        />
      </div>

      {/* Delete Confirmation Dialog */}
      <BulkActionDialog
        open={showDeleteDialog}
        onOpenChange={setShowDeleteDialog}
        title="Delete Selected Leads"
        description={`Are you sure you want to delete ${selectedRows.length} selected lead${selectedRows.length === 1 ? "" : "s"}? This action cannot be undone.`}
        confirmLabel="Delete"
        onConfirm={handleConfirmDelete}
        isLoading={bulkUpdateMutation.isPending}
        variant="destructive"
      />
    </div>
  );
}
