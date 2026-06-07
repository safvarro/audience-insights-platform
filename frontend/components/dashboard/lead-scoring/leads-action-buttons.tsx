"use client";

import { Button } from "@/components/ui/button";
import { useSalesforceSyncMap, useSalesforceStatus } from "@/hooks/use-salesforce";
import { faSalesforce } from "@fortawesome/free-brands-svg-icons";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { Search, SquareCheckBig, Trash2 } from "lucide-react";
import { useState } from "react";
import { PushToSalesforceDialog } from "./push-to-salesforce-dialog";
import { RemoveFromSalesforceDialog } from "./remove-from-salesforce-dialog";
import { SourceLeadsDialog } from "./source-leads-dialog";
import { UploadLeadScoringDialog } from "./upload-lead-scoring-dialog";

interface LeadsActionButtonsProps {
  selectedProspectIds?: number[];
  pushableProspectIds?: number[];
  selectedSalesforceIds?: string[];
}

export function LeadsActionButtons({
  selectedProspectIds = [],
  pushableProspectIds = [],
  selectedSalesforceIds = [],
}: LeadsActionButtonsProps) {
  const salesforceSyncMap = useSalesforceSyncMap();
  const [sourceOpen, setSourceOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [salesforceOpen, setSalesforceOpen] = useState(false);
  const [removeOpen, setRemoveOpen] = useState(false);

  const { data: sfStatus } = useSalesforceStatus();
  const isSfConnected = sfStatus?.connected ?? false;

  return (
    <>
      {isSfConnected && selectedSalesforceIds.length > 0 && (
        <Button
          variant="outline"
          size="default"
          className="gap-2 text-red-600 hover:text-red-700 hover:bg-red-50 border-red-200"
          onClick={() => setRemoveOpen(true)}
        >
          <Trash2 className="h-4 w-4" />
          Remove {selectedSalesforceIds.length} from Salesforce
        </Button>
      )}
      {isSfConnected && (
        <Button
          variant="outline"
          size="default"
          className="gap-2"
          onClick={() => setSalesforceOpen(true)}
          disabled={pushableProspectIds.length === 0}
        >
          <FontAwesomeIcon icon={faSalesforce} className="h-4 w-4 text-[#1798c1]" />
          {selectedProspectIds.length > 0
            ? `Send ${pushableProspectIds.length} Selected to Salesforce`
            : `Send All (${pushableProspectIds.length}) to Salesforce`}
        </Button>
      )}
      <Button variant="outline" size="default" className="gap-2 bg-white" onClick={() => setSourceOpen(true)}>
        <Search className="h-4 w-4" />
        Source Leads
      </Button>
      <Button variant="outline" size="default" className="gap-2 bg-white" onClick={() => setUploadOpen(true)}>
        <SquareCheckBig className="h-4 w-4" />
        Score Leads
      </Button>

      <SourceLeadsDialog open={sourceOpen} onOpenChange={setSourceOpen} />
      <UploadLeadScoringDialog open={uploadOpen} onOpenChange={setUploadOpen} />
      <PushToSalesforceDialog
        prospectIds={pushableProspectIds}
        open={salesforceOpen}
        onOpenChange={setSalesforceOpen}
      />
      {salesforceSyncMap && (
        <RemoveFromSalesforceDialog
          salesforceIds={selectedSalesforceIds}
          open={removeOpen}
          onOpenChange={setRemoveOpen}
        />
      )}
    </>
  );
}
