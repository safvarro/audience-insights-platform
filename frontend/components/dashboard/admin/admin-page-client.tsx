"use client";

import { useState } from "react";
import { useAdminUsers } from "@/hooks/use-admin-data";
import AdminFilterBar from "./admin-filter-bar";
import AdminUserTable from "./admin-user-table";
import DataSourcesSection from "./data-sources-section";
import EditUserDialog from "./edit-user-dialog";
import type { AdminUser } from "@/app/api/admin/users/route";
import { cn } from "@/lib/utils";

type AdminTab = "users" | "data-sources";

const TABS: { key: AdminTab; label: string }[] = [
  { key: "users", label: "Users" },
  { key: "data-sources", label: "Data Sources" },
];

export default function AdminPageClient() {
  const [activeTab, setActiveTab] = useState<AdminTab>("users");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedUser, setSelectedUser] = useState<AdminUser | null>(null);
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);

  const { data, isLoading, error } = useAdminUsers(searchQuery);

  const handleEditUser = (user: AdminUser) => {
    setSelectedUser(user);
    setIsEditDialogOpen(true);
  };

  const handleCloseDialog = () => {
    setIsEditDialogOpen(false);
    setSelectedUser(null);
  };

  return (
    <div className="flex flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-bold">Admin Panel</h1>
        <p className="text-muted-foreground">
          Manage users, data sources, and permissions
        </p>
      </div>

      <div className="flex gap-4 border-b">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={cn(
              "px-1 pb-2 text-sm font-medium transition-colors relative",
              activeTab === tab.key
                ? "text-foreground"
                : "text-muted-foreground hover:text-foreground"
            )}
          >
            {tab.label}
            {activeTab === tab.key && (
              <span className="absolute bottom-0 left-0 right-0 h-0.5 bg-foreground rounded-full" />
            )}
          </button>
        ))}
      </div>

      {activeTab === "users" && (
        <>
          <AdminFilterBar
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            totalCount={data?.totalCount ?? 0}
            isLoading={isLoading}
          />

          {error && (
            <div className="text-destructive text-sm">
              Failed to load users. Please try again.
            </div>
          )}

          <AdminUserTable
            users={data?.users ?? []}
            isLoading={isLoading}
            onEditUser={handleEditUser}
          />

          <EditUserDialog
            user={selectedUser}
            open={isEditDialogOpen}
            onOpenChange={setIsEditDialogOpen}
            onClose={handleCloseDialog}
          />
        </>
      )}

      {activeTab === "data-sources" && <DataSourcesSection />}
    </div>
  );
}
