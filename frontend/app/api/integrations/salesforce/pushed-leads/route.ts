import { getSalesforceTokens, queryPushedLeads } from "@/lib/salesforce";
import { getUserDataSource, NoDataSourceError } from "@/lib/auth";
import { auth } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";
import { captureApiError } from "@/lib/sentry";

export async function GET() {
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

  try {
    const pushedLeads = await queryPushedLeads(userId, tokens, dataSource);
    return NextResponse.json(pushedLeads);
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/pushed-leads", method: "GET" });
    const message =
      error instanceof Error ? error.message : "Failed to query pushed leads";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
