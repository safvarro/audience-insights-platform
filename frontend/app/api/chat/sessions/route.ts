import { hasFeatureAccess } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { captureApiError } from "@/lib/sentry";
import { auth } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";

const EXTERNAL_API_BASE = process.env.EXTERNAL_API_BASE_URL!;

export async function GET() {
  const { userId } = await auth();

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

  try {
    const response = await backendFetch(
      `${EXTERNAL_API_BASE}/api/chat/sessions?clerk_user_id=${userId}`,
      {
        method: "GET",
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
    captureApiError(error, { route: "/api/chat/sessions", method: "GET" });
    return NextResponse.json(
      { error: "Failed to fetch chat sessions" },
      { status: 502 },
    );
  }
}
