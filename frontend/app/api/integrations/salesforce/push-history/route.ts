import { NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { clerkClient } from "@clerk/nextjs/server";
import type { SalesforcePushHistoryRecord } from "@/types/salesforce";
import { captureApiError } from "@/lib/sentry";

export async function GET() {
  const { userId } = await auth();
  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  try {
    const client = await clerkClient();
    const user = await client.users.getUser(userId);
    const history = (user.privateMetadata?.salesforcePushHistory as SalesforcePushHistoryRecord[]) || [];
    return NextResponse.json(history);
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/push-history", method: "GET" });
    return NextResponse.json({ error: "Failed to fetch push history" }, { status: 500 });
  }
}

export async function POST(request: Request) {
  const { userId } = await auth();
  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  try {
    const body = await request.json();
    const { trigger, total, successful, enriched, failed, skipped } = body;

    // Validate required fields
    if (!trigger || !["Auto-push", "Manual"].includes(trigger)) {
      return NextResponse.json({ error: "trigger must be 'Auto-push' or 'Manual'" }, { status: 400 });
    }
    if (typeof total !== "number" || typeof successful !== "number" || typeof enriched !== "number" || typeof failed !== "number" || typeof skipped !== "number") {
      return NextResponse.json({ error: "total, successful, enriched, failed, skipped must be numbers" }, { status: 400 });
    }

    const record: SalesforcePushHistoryRecord = {
      id: crypto.randomUUID(),
      timestamp: new Date().toISOString(),
      trigger,
      total,
      successful,
      enriched,
      failed,
      skipped,
    };

    const client = await clerkClient();
    const user = await client.users.getUser(userId);
    const existing = (user.privateMetadata?.salesforcePushHistory as SalesforcePushHistoryRecord[]) || [];

    // Circular buffer: newest first, max 30 records
    const updated = [record, ...existing].slice(0, 30);

    await client.users.updateUserMetadata(userId, {
      privateMetadata: {
        ...user.privateMetadata,
        salesforcePushHistory: updated,
      },
    });

    return NextResponse.json(updated);
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/push-history", method: "POST" });
    return NextResponse.json({ error: "Failed to save push history" }, { status: 500 });
  }
}
