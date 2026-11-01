import { NextResponse } from "next/server";
import { del } from "@vercel/blob";
import { backendFetch } from "@/lib/jwt";
import { verifyQStashSignature } from "@/lib/qstash";
import type { LeadScoringJobPayload } from "@/lib/qstash";
import { updateJob } from "@/lib/redis";
import { captureApiError } from "@/lib/sentry";

// Vercel Fluid Compute ceiling (~13 min)
export const maxDuration = 800;

export async function POST(request: Request) {
  let rawBody: string;
  try {
    rawBody = await verifyQStashSignature(
      request,
      `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/run-lead-scoring`,
    );
  } catch {
    return NextResponse.json({ error: "Invalid signature" }, { status: 401 });
  }

  const payload = JSON.parse(rawBody) as LeadScoringJobPayload;
  const { jobId, userId: _userId, dataSource, blobUrl } = payload;

  await updateJob(jobId, { status: "processing" });

  try {
    // Download CSV from Vercel Blob
    const blobResponse = await fetch(blobUrl);
    if (!blobResponse.ok) {
      throw new Error(`Failed to download blob: ${blobResponse.status}`);
    }
    const csvBlob = await blobResponse.blob();

    // Forward as FormData to backend
    const formData = new FormData();
    formData.append("file", csvBlob, "leads.csv");

    const response = await backendFetch(
      `${process.env.EXTERNAL_API_BASE_URL}/api/lead_scoring`,
      {
        method: "POST",
        headers: {
          "Data-Source": dataSource,
        },
        body: formData,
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
      // Backend streams response — last line is the JSON result
      const text = await response.text();
      const lines = text.trim().split("\n").filter(Boolean);
      const lastLine = lines[lines.length - 1];
      const data = JSON.parse(lastLine);

      await updateJob(jobId, {
        status: "done",
        finishedAt: new Date().toISOString(),
        count: typeof data.count === "number" ? data.count : undefined,
        details: data.details ?? undefined,
      });
    }
  } catch (error) {
    captureApiError(error, { route: "/api/qstash/run-lead-scoring", method: "POST" });
    await updateJob(jobId, {
      status: "error",
      finishedAt: new Date().toISOString(),
      error: error instanceof Error ? error.message : "Lead scoring failed",
    });
  }

  // Always clean up the blob, even on error
  try {
    await del(blobUrl);
  } catch (error) {
    captureApiError(error, { route: "/api/qstash/run-lead-scoring", method: "POST" });
  }

  // Always 200 so QStash does not retry
  return NextResponse.json({ ok: true });
}
