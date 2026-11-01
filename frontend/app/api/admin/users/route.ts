import { clerkClient } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";
import { requireAdmin, ForbiddenError, UnauthorizedError } from "@/lib/auth";
import { captureApiError } from "@/lib/sentry";
import type { DataSource, FeatureKey } from "@/types/globals";

export interface AdminUser {
  id: string;
  email: string | null;
  firstName: string | null;
  lastName: string | null;
  imageUrl: string;
  dataSource: DataSource | null;
  featureAccess: Partial<Record<FeatureKey, boolean>>;
  isAdmin: boolean;
  createdAt: number;
}

export interface AdminUsersResponse {
  users: AdminUser[];
  totalCount: number;
}

export async function GET(request: Request) {
  try {
    await requireAdmin();
  } catch (error) {
    if (error instanceof UnauthorizedError) {
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
    }
    if (error instanceof ForbiddenError) {
      return NextResponse.json({ error: "Forbidden" }, { status: 403 });
    }
    throw error;
  }

  const { searchParams } = new URL(request.url);
  const query = searchParams.get("query") || "";
  const limit = Math.min(parseInt(searchParams.get("limit") || "50"), 100);
  const offset = parseInt(searchParams.get("offset") || "0");

  try {
    const clerk = await clerkClient();

    const usersResponse = await clerk.users.getUserList({
      limit,
      offset,
      query: query || undefined,
    });

    const users: AdminUser[] = usersResponse.data.map((user) => {
      const metadata = user.publicMetadata as { dataSource?: DataSource; admin?: boolean; featureAccess?: Partial<Record<FeatureKey, boolean>> } | undefined;
      return {
        id: user.id,
        email: user.primaryEmailAddress?.emailAddress ?? null,
        firstName: user.firstName,
        lastName: user.lastName,
        imageUrl: user.imageUrl,
        dataSource: metadata?.dataSource ?? null,
        featureAccess: metadata?.featureAccess ?? {},
        isAdmin: metadata?.admin === true,
        createdAt: user.createdAt,
      };
    });

    const response: AdminUsersResponse = {
      users,
      totalCount: usersResponse.totalCount,
    };

    return NextResponse.json(response);
  } catch (error) {
    captureApiError(error, { route: "/api/admin/users", method: "GET" });
    return NextResponse.json({ error: "Failed to fetch users" }, { status: 500 });
  }
}
