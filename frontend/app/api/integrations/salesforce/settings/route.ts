import { NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { clerkClient } from "@clerk/nextjs/server";
import { captureApiError } from "@/lib/sentry";

export async function GET() {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const client = await clerkClient();
    const user = await client.users.getUser(userId);
    const autoPush = user.privateMetadata?.salesforceAutoPush !== false;

    return NextResponse.json({ autoPush });
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/settings", method: "GET" });
    return NextResponse.json(
      { error: "Failed to fetch settings" },
      { status: 500 },
    );
  }
}

export async function PATCH(request: Request) {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const body = await request.json();
    const { autoPush } = body;

    if (typeof autoPush !== "boolean") {
      return NextResponse.json(
        { error: "autoPush must be a boolean" },
        { status: 400 },
      );
    }

    const client = await clerkClient();
    const user = await client.users.getUser(userId);

    await client.users.updateUserMetadata(userId, {
      privateMetadata: {
        ...user.privateMetadata,
        salesforceAutoPush: autoPush,
      },
    });

    return NextResponse.json({ autoPush });
  } catch (error) {
    captureApiError(error, { route: "/api/integrations/salesforce/settings", method: "PATCH" });
    return NextResponse.json(
      { error: "Failed to update settings" },
      { status: 500 },
    );
  }
}
