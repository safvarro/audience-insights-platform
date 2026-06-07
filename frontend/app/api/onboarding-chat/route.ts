import { hasFeatureAccess, isValidDataSource } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { captureApiError } from "@/lib/sentry";
import { auth } from "@clerk/nextjs/server";
import { NextRequest, NextResponse } from "next/server";

export const maxDuration = 300; // 5 minutes — AI chat responses can be slow

const EXTERNAL_API_BASE = process.env.EXTERNAL_API_BASE_URL!;

export async function POST(request: NextRequest) {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const canAccess = await hasFeatureAccess("ai-chat");
  if (!canAccess) {
    return NextResponse.json(
      { error: "AI Chat access required" },
      { status: 403 },
    );
  }

  const dataSource = sessionClaims?.metadata?.dataSource;

  if (!dataSource || !isValidDataSource(dataSource)) {
    return NextResponse.json(
      { error: "No data source assigned to user" },
      { status: 403 },
    );
  }

  try {
    const body = await request.json();
    const { session_id, message } = body;

    if (!session_id || !message) {
      return NextResponse.json(
        { error: "session_id and message are required" },
        { status: 400 },
      );
    }

    const response = await backendFetch(
      `${EXTERNAL_API_BASE}/api/onboarding-chat`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Data-Source": dataSource,
        },
        body: JSON.stringify({ session_id, message, clerk_user_id: userId }),
      },
    );

    if (!response.ok) {
      const errorBody = await response.text();
      return NextResponse.json(
        { error: errorBody || response.statusText },
        { status: response.status },
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/onboarding-chat", method: "POST" });
    return NextResponse.json(
      { error: "Failed to fetch from onboarding chat API" },
      { status: 502 },
    );
  }
}
