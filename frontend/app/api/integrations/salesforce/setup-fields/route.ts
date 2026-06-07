import { auth, clerkClient } from "@clerk/nextjs/server";
import { NextRequest, NextResponse } from "next/server";
import { getSalesforceTokens, createCustomFields } from "@/lib/salesforce";
import { captureApiError } from "@/lib/sentry";

// eslint-disable-next-line @typescript-eslint/no-unused-vars
export async function POST(request?: NextRequest) {
  const { userId } = await auth();
  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const tokens = await getSalesforceTokens(userId);
  if (!tokens) {
    return NextResponse.json({ error: "Not connected to Salesforce" }, { status: 400 });
  }

  try {
    // Run synchronously so FLS grants are complete before this request returns.
    // createCustomFields creates fields + grants PermissionSet FLS in one pass.
    const result = await createCustomFields(userId, tokens);
    const client = await clerkClient();
    const isCompleted = result.failed === 0;
    await client.users.updateUserMetadata(userId, {
      privateMetadata: {
        salesforceFieldStatus: {
          status: isCompleted ? "completed" : "partial",
          createdAt: new Date().toISOString(),
          total: result.total,
          created: result.created,
          existed: result.existed,
          failed: result.failed,
          results: result.results,
          // Only set fieldReady: false when all fields were created (status=completed)
          // Partial/failed states don't need propagation polling
          // Always clear propagationTimedOut so re-sync restarts polling
          ...(isCompleted ? { fieldReady: false, propagationTimedOut: false } : {}),
        },
      },
    });
    return NextResponse.json({ success: true, status: "completed", result });
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/setup-fields", method: "POST" });
    const client = await clerkClient();
    await client.users.updateUserMetadata(userId, {
      privateMetadata: {
        salesforceFieldStatus: {
          status: "failed",
          createdAt: new Date().toISOString(),
          error: error instanceof Error ? error.message : "Unknown error",
        },
      },
    });
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Setup failed" },
      { status: 500 },
    );
  }
}
