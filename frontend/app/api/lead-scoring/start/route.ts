import { NextRequest, NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { randomUUID } from "node:crypto";
import { put } from "@vercel/blob";
import { isValidDataSource } from "@/lib/auth";
import { captureApiError } from "@/lib/sentry";
import { scheduleLeadScoringJob } from "@/lib/qstash";
import { setJob, updateJob } from "@/lib/redis";
import type { PipelineJob } from "@/types/api";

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

  const formData = await request.formData();
  const file = formData.get("file");

  if (!file || !(file instanceof File)) {
    return NextResponse.json(
      { error: "No file provided" },
      { status: 400 },
    );
  }

  const jobId = randomUUID();

  // Upload CSV to Vercel Blob
  let blobUrl: string;
  try {
    const blob = await put(`lead-scoring/${jobId}.csv`, file, {
      access: "public",
      addRandomSuffix: false,
    });
    blobUrl = blob.url;
  } catch (error) {
    captureApiError(error, { route: "/api/lead-scoring/start", method: "POST" });
    return NextResponse.json(
      { error: "Failed to upload file" },
      { status: 502 },
    );
  }

  // Create job in Redis
  const job: PipelineJob = {
    jobId,
    type: "lead-scoring",
    status: "pending",
    userId,
    startedAt: new Date().toISOString(),
  };
  await setJob(job);

  // Schedule QStash webhook
  try {
    await scheduleLeadScoringJob({
      jobId,
      userId,
      dataSource,
      blobUrl,
    });
  } catch (error) {
    captureApiError(error, { route: "/api/lead-scoring/start", method: "POST" });
    await updateJob(jobId, {
      status: "error",
      finishedAt: new Date().toISOString(),
      error:
        error instanceof Error
          ? error.message
          : "Failed to schedule scoring job",
    });
    return NextResponse.json(
      { error: "Failed to schedule scoring job" },
      { status: 502 },
    );
  }

  return NextResponse.json(
    { jobId, status: "pending" as const },
    { status: 202 },
  );
}
