import { NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { getSalesforceTokens, getSalesforceFieldStatus } from "@/lib/salesforce";
import { clerkClient } from "@clerk/nextjs/server";
import type { SalesforceConnectionStatus } from "@/types/salesforce";
import { captureApiError } from "@/lib/sentry";

export async function GET() {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const tokens = await getSalesforceTokens(userId);

    if (!tokens) {
      const status: SalesforceConnectionStatus = { connected: false };
      return NextResponse.json(status);
    }

    const client = await clerkClient();
    const user = await client.users.getUser(userId);
    const connectedAt = user.privateMetadata?.salesforceConnectedAt as string | undefined;

    const fieldSetup = await getSalesforceFieldStatus(userId);

    const status: SalesforceConnectionStatus = {
      connected: true,
      instanceUrl: tokens.instance_url,
      connectedAt,
      fieldSetup,
    };
    return NextResponse.json(status);
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/status", method: "GET" });
    return NextResponse.json(
      { error: "Failed to check connection status" },
      { status: 500 },
    );
  }
}
