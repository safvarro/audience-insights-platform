"use client";

import type { AdminUser } from "@/app/api/admin/users/route";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useDataSources,
  useUpdateUser,
} from "@/hooks/use-admin-data";
import type { DataSource } from "@/types/globals";
import { Loader2 } from "lucide-react";
import { useState } from "react";

interface EditUserDialogProps {
  user: AdminUser | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onClose: () => void;
}

function EditUserDialogContent({
  user,
  onClose,
}: {
  user: AdminUser;
  onClose: () => void;
}) {
  const [selectedDataSource, setSelectedDataSource] = useState<string>(
    user.dataSource ?? "none"
  );
  const [audiencesAccess, setAudiencesAccess] = useState<boolean>(
    user.featureAccess?.audiences === true
  );
  const [aiChatAccess, setAiChatAccess] = useState<boolean>(
    user.featureAccess?.["ai-chat"] === true
  );
  const { mutate: updateUserMutation, isPending } = useUpdateUser();
  const {
    data: dataSourcesData,
    isLoading: isLoadingDataSources,
    isError: isDataSourcesError,
  } = useDataSources();

  const handleSave = () => {
    const dataSource: DataSource | null =
      selectedDataSource === "none" ? null : (selectedDataSource as DataSource);

    updateUserMutation(
      {
        userId: user.id,
        dataSource,
        featureAccess: { audiences: audiencesAccess, "ai-chat": aiChatAccess },
      },
      {
        onSuccess: () => {
          onClose();
        },
      }
    );
  };

  const userName =
    user.firstName || user.lastName
      ? `${user.firstName ?? ""} ${user.lastName ?? ""}`.trim()
      : user.email ?? "User";

  return (
    <>
      <DialogHeader>
        <DialogTitle>Edit User</DialogTitle>
        <DialogDescription>Update data source for {userName}</DialogDescription>
      </DialogHeader>

      <div className="py-4">
        <label className="text-sm font-medium mb-2 block">Data Source</label>
        {isLoadingDataSources ? (
          <Skeleton className="h-9 w-full" />
        ) : isDataSourcesError ? (
          <p className="text-sm text-destructive">
            Failed to load data sources. Please try again.
          </p>
        ) : (
          <Select
            value={selectedDataSource}
            onValueChange={setSelectedDataSource}
            disabled={isPending}
          >
            <SelectTrigger className="w-full">
              <SelectValue placeholder="Select a data source" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none">Not Assigned</SelectItem>
              {dataSourcesData?.map((ds) => (
                <SelectItem key={ds.name} value={ds.name}>
                  {ds.display_name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
      </div>

      <div className="pb-4">
        <label className="text-sm font-medium mb-2 block">Feature Access</label>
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
                audiencesAccess ? "translate-x-4 ml-0.5" : "translate-x-0 ml-0.5"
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
                aiChatAccess ? "translate-x-4 ml-0.5" : "translate-x-0 ml-0.5"
              }`}
            />
          </button>
        </div>
      </div>

      <DialogFooter>
        <Button variant="outline" onClick={onClose} disabled={isPending}>
          Cancel
        </Button>
        <Button
          onClick={handleSave}
          disabled={isPending || isLoadingDataSources || isDataSourcesError}
        >
          {isPending && <Loader2 className="h-4 w-4 animate-spin" />}
          Save Changes
        </Button>
      </DialogFooter>
    </>
  );
}

export default function EditUserDialog({
  user,
  open,
  onOpenChange,
  onClose,
}: EditUserDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        {user && <EditUserDialogContent user={user} onClose={onClose} />}
      </DialogContent>
    </Dialog>
  );
}
