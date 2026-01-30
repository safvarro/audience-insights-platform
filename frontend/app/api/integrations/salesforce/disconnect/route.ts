import { NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { getSalesforceTokens, removeSalesforceTokens } from "@/lib/salesforce";
import { captureApiError } from "@/lib/sentry";

export async function POST() {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const tokens = await getSalesforceTokens(userId);

    if (tokens) {
      // Attempt to revoke the token (best effort)
      try {
        await fetch(
          `${tokens.instance_url}/services/oauth2/revoke`,
          {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: new URLSearchParams({ token: tokens.access_token }),
          },
        );
      } catch {
        // Revocation failure is non-critical
        console.warn("Salesforce token revocation failed (non-critical)");
      }
    }

    await removeSalesforceTokens(userId);

    return NextResponse.json({ success: true });
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/disconnect", method: "POST" });
    return NextResponse.json(
      { error: "Failed to disconnect" },
      { status: 500 },
    );
  }
}
