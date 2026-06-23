import { auth, clerkClient } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";
import {
  getSalesforceTokens,
  getSalesforceFieldStatus,
  checkCustomFields,
  CUSTOM_FIELD_KEYS,
} from "@/lib/salesforce";
import { captureApiError } from "@/lib/sentry";

const MAX_PROPAGATION_MS = 35 * 60 * 1000; // 35 minutes

export async function GET() {
  const { userId } = await auth();
  if (!userId) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const fieldStatus = await getSalesforceFieldStatus(userId);
  // Already confirmed ready — nothing to do
  if (!fieldStatus || fieldStatus.fieldReady === true) {
    return NextResponse.json({ ready: fieldStatus?.fieldReady ?? false, missingFields: [] });
  }

  const tokens = await getSalesforceTokens(userId);
  if (!tokens) return NextResponse.json({ error: "Not connected" }, { status: 400 });

  // Only apply the 35-min propagation timeout for NEW connections that are actively waiting.
  // Legacy users (fieldReady === undefined) connected before this feature was added — skip timeout.
  const isNewPropagation = fieldStatus.fieldReady === false;
  if (isNewPropagation) {
    const elapsed = Date.now() - new Date(fieldStatus.createdAt).getTime();
    if (elapsed > MAX_PROPAGATION_MS) {
      const client = await clerkClient();
      await client.users.updateUserMetadata(userId, {
        privateMetadata: {
          salesforceFieldStatus: { ...fieldStatus, propagationTimedOut: true, fieldReady: false },
        },
      });
      return NextResponse.json({ ready: false, timedOut: true, missingFields: [] });
    }
  }

  try {
    const availableFields = await checkCustomFields(userId, tokens);
    const missingFields = CUSTOM_FIELD_KEYS.filter((f) => !availableFields.has(f));
    const ready = missingFields.length === 0;

    const client = await clerkClient();
    await client.users.updateUserMetadata(userId, {
      privateMetadata: {
        salesforceFieldStatus: {
          ...fieldStatus,
          fieldReady: ready,
          propagationTimedOut: false,
          ...(ready ? { fieldReadyAt: new Date().toISOString() } : {}),
        },
      },
    });

    return NextResponse.json({ ready, missingFields });
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/verify-fields", method: "GET" });
    return NextResponse.json({ ready: false, missingFields: [], error: "describe failed" });
  }
}
