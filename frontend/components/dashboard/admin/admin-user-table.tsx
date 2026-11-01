"use client";

import type { AdminUser } from "@/app/api/admin/users/route";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Loader2, Pencil } from "lucide-react";
import Image from "next/image";

interface AdminUserTableProps {
  users: AdminUser[];
  isLoading: boolean;
  onEditUser: (user: AdminUser) => void;
}

function getDataSourceLabel(dataSource: string | null): string {
  if (!dataSource) return "Not Assigned";
  return dataSource
    .split(/[-_]/)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function getDataSourceVariant(
  dataSource: string | null
): "default" | "secondary" | "outline" {
  if (!dataSource) return "outline";
  return "secondary";
}

export default function AdminUserTable({
  users,
  isLoading,
  onEditUser,
}: AdminUserTableProps) {
  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (users.length === 0) {
    return (
      <div className="flex items-center justify-center py-12 text-muted-foreground">
        No users found
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-md border">
      <table className="w-full text-sm">
        <thead className="bg-muted/50 border-b">
          <tr>
            <th className="px-4 py-3 text-left font-medium">User</th>
            <th className="px-4 py-3 text-left font-medium">Email</th>
            <th className="px-4 py-3 text-left font-medium">Data Source</th>
            <th className="px-4 py-3 text-left font-medium">Audiences</th>
            <th className="px-4 py-3 text-left font-medium">Role</th>
            <th className="px-4 py-3 text-left font-medium">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {users.map((user) => (
            <tr key={user.id} className="hover:bg-muted/30 transition-colors">
              <td className="px-4 py-3">
                <div className="flex items-center gap-3">
                  <Image
                    src={user.imageUrl}
                    alt=""
                    width={32}
                    height={32}
                    className="rounded-full object-cover size-8"
                  />
                  <span className="font-medium">
                    {user.firstName || user.lastName
                      ? `${user.firstName ?? ""} ${user.lastName ?? ""}`.trim()
                      : "No name"}
                  </span>
                </div>
              </td>
              <td className="px-4 py-3 text-muted-foreground">
                {user.email ?? "No email"}
              </td>
              <td className="px-4 py-3">
                <Badge variant={getDataSourceVariant(user.dataSource)}>
                  {getDataSourceLabel(user.dataSource)}
                </Badge>
              </td>
              <td className="px-4 py-3">
                {user.isAdmin ? (
                  <Badge variant="default">Always</Badge>
                ) : user.featureAccess?.audiences ? (
                  <Badge variant="secondary">Enabled</Badge>
                ) : (
                  <Badge variant="outline">Disabled</Badge>
                )}
              </td>
              <td className="px-4 py-3">
                {user.isAdmin ? (
                  <Badge variant="default">Admin</Badge>
                ) : (
                  <Badge variant="outline">User</Badge>
                )}
              </td>
              <td className="px-4 py-3">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onEditUser(user)}
                >
                  <Pencil className="h-4 w-4" />
                  Edit
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
