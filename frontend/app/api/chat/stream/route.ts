import { hasFeatureAccess, isValidDataSource } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { auth } from "@clerk/nextjs/server";
import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const maxDuration = 300;

const EXTERNAL_API_BASE = process.env.EXTERNAL_API_BASE_URL!;

export async function POST(request: NextRequest) {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const canAccess = await hasFeatureAccess("ai-chat");
  if (!canAccess) {
    return NextResponse.json({ error: "AI Chat access required" }, { status: 403 });
  }

  const dataSource = sessionClaims?.metadata?.dataSource;
  if (!dataSource || !isValidDataSource(dataSource)) {
    return NextResponse.json(
      { error: "No data source assigned to user" },
      { status: 403 },
    );
  }

  let body: { session_id?: string; message?: string };
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid request body" }, { status: 400 });
  }

  const { session_id, message } = body;
  if (!session_id || !message) {
    return NextResponse.json(
      { error: "session_id and message are required" },
      { status: 400 },
    );
  }

  const upstream = await backendFetch(`${EXTERNAL_API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Data-Source": dataSource,
    },
    body: JSON.stringify({ session_id, message, clerk_user_id: userId }),
  });

  if (!upstream.ok) {
    const errorBody = await upstream.text();
    return NextResponse.json(
      { error: errorBody || upstream.statusText },
      { status: upstream.status },
    );
  }

  // Pipe upstream.body straight through — do NOT call .text() or .json()
  return new Response(upstream.body, {
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache",
      "X-Accel-Buffering": "no",
    },
  });
}
