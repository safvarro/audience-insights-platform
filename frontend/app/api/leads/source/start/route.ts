/**
 * POST /api/leads/source/start
 *
 * DEBUG MODE — calls the Python backend /api/new_leads directly and
 * synchronously. No QStash, no Redis, no job-tracking overhead.
 * Backend logs are visible in real-time in the uvicorn terminal.
 *
 * Returns { jobId, status: "done", count } on success so the existing
 * hook (useSourceLeadsWithAutoPush) can still invalidate the prospects
 * query without any changes.
 */
import { NextRequest, NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { randomUUID } from "node:crypto";
import { isValidDataSource } from "@/lib/auth";
import { captureApiError } from "@/lib/sentry";
import { backendFetch } from "@/lib/jwt";

// Lead generation can take several minutes — entity_find + CSV + entity_enrich.
export const maxDuration = 800;

export async function POST(request: NextRequest) {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const dataSource = sessionClaims?.metadata?.dataSource;
  if (!dataSource || !isValidDataSource(dataSource)) {
    return NextResponse.json(
      { error: "No data source assigned to user" },
      { status: 403 },
    );
  }

  const body = await request.json().catch(() => null);
  if (!body?.category || !body?.personaName) {
    return NextResponse.json(
      { error: "category and personaName are required" },
      { status: 400 },
    );
  }

  const category = String(body.category);
  const personaName = String(body.personaName);
  const limit = typeof body.limit === "number" ? body.limit : 100;
  const jobId = randomUUID();

  try {
    const response = await backendFetch(
      `${process.env.EXTERNAL_API_BASE_URL}/api/new_leads`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Data-Source": dataSource,
        },
        body: JSON.stringify({
          category,
          persona_name: personaName,
          limit,
        }),
      },
    );

    if (!response.ok) {
      const errorText = await response.text().catch(() => response.statusText);
      return NextResponse.json(
        {
          jobId,
          status: "error" as const,
          error: `Backend ${response.status}: ${errorText}`.slice(0, 300),
        },
        { status: 502 },
      );
    }

    const data: unknown = await response.json().catch(() => null);
    const count = extractLeadCount(data);

    return NextResponse.json({ jobId, status: "done" as const, count });
  } catch (error) {
    captureApiError(error, { route: "/api/leads/source/start", method: "POST" });
    return NextResponse.json(
      {
        jobId,
        status: "error" as const,
        error: error instanceof Error ? error.message : "Backend call failed",
      },
      { status: 502 },
    );
  }
}

function extractLeadCount(data: unknown): number | undefined {
  if (data && typeof data === "object") {
    const obj = data as Record<string, unknown>;
    if (typeof obj.generated === "number") return obj.generated;
    if (typeof obj.count === "number") return obj.count;
    if (Array.isArray(obj.leads)) return obj.leads.length;
  }
  if (Array.isArray(data)) return data.length;
  return undefined;
}
