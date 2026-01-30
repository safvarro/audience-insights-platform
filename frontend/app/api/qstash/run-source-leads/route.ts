import { NextResponse } from "next/server";
import { Receiver } from "@upstash/qstash";
import { backendFetch } from "@/lib/jwt";
import { updateJob } from "@/lib/redis";
import type { SourceLeadsJobPayload } from "@/lib/qstash";
import { captureApiError } from "@/lib/sentry";

// Vercel Fluid Compute ceiling (~13 min).
export const maxDuration = 800;

export async function POST(request: Request) {
  const receiver = new Receiver({
    currentSigningKey: process.env.QSTASH_CURRENT_SIGNING_KEY!,
    nextSigningKey: process.env.QSTASH_NEXT_SIGNING_KEY!,
  });

  const signature = request.headers.get("upstash-signature");
  if (!signature) {
    return NextResponse.json({ error: "Missing signature" }, { status: 401 });
  }

  const rawBody = await request.text();

  try {
    const isValid = await receiver.verify({
      body: rawBody,
      signature,
      url: `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/run-source-leads`,
    });
    if (!isValid) {
      return NextResponse.json({ error: "Invalid signature" }, { status: 401 });
    }
  } catch {
    return NextResponse.json({ error: "Invalid signature" }, { status: 401 });
  }

  const payload = JSON.parse(rawBody) as SourceLeadsJobPayload;
  const { jobId, dataSource, category, personaName, limit } = payload;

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
      await updateJob(jobId, {
        status: "error",
        finishedAt: new Date().toISOString(),
        error: `Backend ${response.status}: ${errorText}`.slice(0, 500),
      });
    } else {
      const data: unknown = await response.json().catch(() => null);
      const count = extractLeadCount(data);
      await updateJob(jobId, {
        status: "done",
        finishedAt: new Date().toISOString(),
        count,
      });
    }
  } catch (error) {
    captureApiError(error, { route: "/api/qstash/run-source-leads", method: "POST" });
    await updateJob(jobId, {
      status: "error",
      finishedAt: new Date().toISOString(),
      error: error instanceof Error ? error.message : "Backend call failed",
    });
  }

  // Always 200 so QStash does not retry and duplicate sourcing.
  return NextResponse.json({ ok: true });
}

function extractLeadCount(data: unknown): number | undefined {
  if (data && typeof data === "object") {
    const obj = data as Record<string, unknown>;
    if (typeof obj.count === "number") return obj.count;
    if (Array.isArray(obj.leads)) return obj.leads.length;
  }
  if (Array.isArray(data)) return data.length;
  return undefined;
}
