import { deleteLeadsBatch, getSalesforceTokens, verifyLeadOwnership } from "@/lib/salesforce";
import { getUserDataSource, NoDataSourceError } from "@/lib/auth";
import type { SalesforceDeleteResponse } from "@/types/salesforce";
import { auth } from "@clerk/nextjs/server";
import { NextRequest, NextResponse } from "next/server";
import { captureApiError } from "@/lib/sentry";

export async function POST(request: NextRequest) {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  // Get user's data source for authorization
  let dataSource: string;
  try {
    dataSource = await getUserDataSource();
  } catch (error) {
    if (error instanceof NoDataSourceError) {
      return NextResponse.json(
        { error: "No data source assigned to user" },
        { status: 403 },
      );
    }
    throw error;
  }

  const tokens = await getSalesforceTokens(userId);
  if (!tokens) {
    return NextResponse.json(
      { error: "Salesforce not connected. Please connect first." },
      { status: 400 },
    );
  }

  let salesforceIds: string[];
  try {
    const body = await request.json();
    salesforceIds = body.salesforceIds;
    if (!Array.isArray(salesforceIds) || salesforceIds.length === 0) {
      return NextResponse.json(
        { error: "salesforceIds must be a non-empty array" },
        { status: 400 },
      );
    }

    // Salesforce IDs are 15 or 18 alphanumeric characters
    const sfIdPattern = /^[a-zA-Z0-9]{15,18}$/;
    if (!salesforceIds.every(id => typeof id === 'string' && sfIdPattern.test(id))) {
      return NextResponse.json(
        { error: "Invalid Salesforce ID format" },
        { status: 400 },
      );
    }
  } catch {
    return NextResponse.json(
      { error: "Invalid request body" },
      { status: 400 },
    );
  }

  try {
    // Verify ownership: only delete leads owned by this dataSource
    const ownedIds = await verifyLeadOwnership(userId, tokens, salesforceIds, dataSource);

    // Check if all requested IDs are owned by this dataSource
    const unauthorizedIds = salesforceIds.filter((id) => !ownedIds.has(id));
    if (unauthorizedIds.length > 0) {
      return NextResponse.json(
        { error: "Cannot delete leads that belong to a different data source" },
        { status: 403 },
      );
    }

    const results = await deleteLeadsBatch(userId, tokens, salesforceIds);
    const successful = results.filter((r) => r.success).length;
    const failed = results.filter((r) => !r.success).length;

    const response: SalesforceDeleteResponse = {
      total: results.length,
      successful,
      failed,
      results,
    };

    return NextResponse.json(response);
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/delete-leads", method: "POST" });
    const message =
      error instanceof Error ? error.message : "Failed to delete leads";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
