import { hasFeatureAccess } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { captureApiError } from "@/lib/sentry";
import { auth } from "@clerk/nextjs/server";
import { NextRequest, NextResponse } from "next/server";

const EXTERNAL_API_BASE = process.env.EXTERNAL_API_BASE_URL!;

export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ sessionId: string }> },
) {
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

  const { sessionId } = await params;

  if (!sessionId) {
    return NextResponse.json(
      { error: "sessionId is required" },
      { status: 400 },
    );
  }

  try {
    const response = await backendFetch(
      `${EXTERNAL_API_BASE}/api/chat/sessions/${sessionId}?clerk_user_id=${userId}`,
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
    captureApiError(error, { route: "/api/chat/sessions/[sessionId]", method: "GET" });
    return NextResponse.json(
      { error: "Failed to fetch chat session" },
      { status: 502 },
    );
  }
}

export async function DELETE(
  _request: NextRequest,
  { params }: { params: Promise<{ sessionId: string }> },
) {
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

  const { sessionId } = await params;

  if (!sessionId) {
    return NextResponse.json(
      { error: "sessionId is required" },
      { status: 400 },
    );
  }

  try {
    const response = await backendFetch(
      `${EXTERNAL_API_BASE}/api/chat/sessions/${sessionId}?clerk_user_id=${userId}`,
      {
        method: "DELETE",
      },
    );

    if (!response.ok) {
      const errorBody = await response.text();
      return NextResponse.json(
        { error: errorBody || response.statusText },
        { status: response.status },
      );
    }

    return new NextResponse(null, { status: 204 });
  } catch (error) {
    captureApiError(error, { route: "/api/chat/sessions/[sessionId]", method: "DELETE" });
    return NextResponse.json(
      { error: "Failed to delete chat session" },
      { status: 502 },
    );
  }
}
