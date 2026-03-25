import { storeSalesforceTokens, validateSalesforceInstanceUrl, createCustomFields, getSalesforceTokens } from "@/lib/salesforce";
import type { SalesforceTokens } from "@/types/salesforce";
import { auth, clerkClient } from "@clerk/nextjs/server";
import { cookies } from "next/headers";
import { NextRequest, NextResponse, after } from "next/server";
import { captureApiError } from "@/lib/sentry";

export async function GET(request: NextRequest) {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.redirect(new URL("/", request.url));
  }

  const code = request.nextUrl.searchParams.get("code");
  const state = request.nextUrl.searchParams.get("state");
  const error = request.nextUrl.searchParams.get("error");

  if (error) {
    const errorDescription = request.nextUrl.searchParams.get("error_description") || error;
    return NextResponse.redirect(
      new URL(`/dashboard/integrations?error=${encodeURIComponent(errorDescription)}`, request.url),
    );
  }

  if (!code || !state) {
    return NextResponse.redirect(
      new URL("/dashboard/integrations?error=Missing+authorization+code", request.url),
    );
  }

  // Validate state
  const cookieStore = await cookies();
  const storedState = cookieStore.get("sf_oauth_state")?.value;
  const codeVerifier = cookieStore.get("sf_code_verifier")?.value;

  if (!storedState || storedState !== state) {
    return NextResponse.redirect(
      new URL("/dashboard/integrations?error=Invalid+state+parameter", request.url),
    );
  }

  if (!codeVerifier) {
    return NextResponse.redirect(
      new URL("/dashboard/integrations?error=Missing+code+verifier", request.url),
    );
  }

  // Exchange code for tokens
  try {
    const tokenResponse = await fetch(
      "https://login.salesforce.com/services/oauth2/token",
      {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({
          grant_type: "authorization_code",
          client_id: process.env.SALESFORCE_CLIENT_ID!,
          client_secret: process.env.SALESFORCE_CLIENT_SECRET!,
          redirect_uri: process.env.SALESFORCE_REDIRECT_URI!,
          code,
          code_verifier: codeVerifier,
        }),
      },
    );

    if (!tokenResponse.ok) {
      const errorBody = await tokenResponse.text();
      captureApiError(new Error(`Salesforce token exchange failed: ${errorBody}`), { route: "/api/integrations/salesforce/callback", method: "GET" });
      return NextResponse.redirect(
        new URL("/dashboard/integrations?error=Failed+to+connect+to+Salesforce", request.url),
      );
    }

    const data = await tokenResponse.json();
    validateSalesforceInstanceUrl(data.instance_url);

    const tokens: SalesforceTokens = {
      access_token: data.access_token,
      refresh_token: data.refresh_token,
      instance_url: data.instance_url,
      issued_at: data.issued_at,
    };

    await storeSalesforceTokens(userId, tokens);

    // Trigger field creation asynchronously (FCRT-08)
    after(async () => {
      try {
        // Retrieve stored tokens (INTG-01)
        const storedTokens = await getSalesforceTokens(userId);
        if (!storedTokens) {
          captureApiError(new Error("Field Creation: Tokens not found after storage"), { route: "/api/integrations/salesforce/callback", method: "GET" });
          return;
        }

        // Create custom fields
        const result = await createCustomFields(userId, storedTokens);

        // Persist field creation status (INTG-02)
        const client = await clerkClient();
        await client.users.updateUserMetadata(userId, {
          privateMetadata: {
            salesforceFieldStatus: {
              status: result.failed > 0 ? "partial" : "completed",
              createdAt: new Date().toISOString(),
              total: result.total,
              created: result.created,
              existed: result.existed,
              failed: result.failed,
              results: result.results,
            },
          },
        });
      } catch (error) {
        // Store failure status (permission error or other)
        captureApiError(error, { route: "/api/integrations/salesforce/callback", method: "GET" });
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
      }
    });

    // Clear OAuth cookies
    cookieStore.delete("sf_oauth_state");
    cookieStore.delete("sf_code_verifier");

    return NextResponse.redirect(
      new URL("/dashboard/integrations?connected=salesforce", request.url),
    );
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/callback", method: "GET" });
    return NextResponse.redirect(
      new URL("/dashboard/integrations?error=Connection+failed", request.url),
    );
  }
}
