import { clerkClient } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";
import { requireAdmin, ForbiddenError, UnauthorizedError, isValidDataSource } from "@/lib/auth";
import { captureApiError } from "@/lib/sentry";
import type { DataSource, FeatureKey } from "@/types/globals";

interface UpdateUserRequest {
  dataSource: DataSource | null;
  featureAccess?: Partial<Record<FeatureKey, boolean>>;
}

export async function PATCH(
  request: Request,
  { params }: { params: Promise<{ userId: string }> }
) {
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

  const { userId } = await params;

  let body: UpdateUserRequest;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON" }, { status: 400 });
  }

  const { dataSource, featureAccess } = body;

  // Validate dataSource - must be null or a valid value
  if (dataSource !== null && !isValidDataSource(dataSource)) {
    return NextResponse.json(
      { error: "Invalid dataSource value. Must be a non-empty string or null" },
      { status: 400 }
    );
  }

  try {
    const clerk = await clerkClient();

    // Get current metadata to preserve other fields (like admin)
    const user = await clerk.users.getUser(userId);
    const currentMetadata = user.publicMetadata as Record<string, unknown> | undefined;

    const updatedMetadata: Record<string, unknown> = {
      ...currentMetadata,
      dataSource: dataSource ?? undefined,
    };

    if (featureAccess) {
      updatedMetadata.featureAccess = {
        ...((currentMetadata?.featureAccess as Record<string, boolean> | undefined) ?? {}),
        ...featureAccess,
      };
    }

    await clerk.users.updateUserMetadata(userId, {
      publicMetadata: updatedMetadata,
    });

    return NextResponse.json({ success: true, dataSource });
  } catch (error) {
    captureApiError(error, { route: "/api/admin/users/[userId]", method: "PATCH" });
    return NextResponse.json({ error: "Failed to update user" }, { status: 500 });
  }
}
