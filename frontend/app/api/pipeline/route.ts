import { isValidDataSource } from "@/lib/auth";
import { captureApiError } from "@/lib/sentry";
import { backendFetch } from "@/lib/jwt";
import { schedulePollingJob } from "@/lib/qstash";
import { setJob } from "@/lib/redis";
import { auth } from "@clerk/nextjs/server";
import { randomUUID } from "node:crypto";
import { NextRequest, NextResponse } from "next/server";
import type { PipelineJob } from "@/types/api";

const PIPELINE_URL = `${process.env.EXTERNAL_API_BASE_URL}/api/automation/run_pipeline`;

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

  try {
    const formData = await request.formData();
    const file = formData.get("file");

    if (!file || !(file instanceof File)) {
      return NextResponse.json(
        { error: "No file provided" },
        { status: 400 },
      );
    }

    const upstreamFormData = new FormData();
    upstreamFormData.append("file", file);

    const response = await backendFetch(PIPELINE_URL, {
      method: "POST",
      headers: {
        "Data-Source": dataSource,
      },
      body: upstreamFormData,
    });

    if (!response.ok) {
      const errorBody = await response.text();
      return NextResponse.json(
        { error: errorBody || response.statusText },
        { status: response.status },
      );
    }

    const data = await response.json();
    const pipelineRunId: string | undefined = data.pipeline_run_id;
    if (!pipelineRunId) {
      return NextResponse.json(
        { error: "Backend did not return pipeline_run_id" },
        { status: 502 },
      );
    }

    // Create job in Redis
    const jobId = randomUUID();
    const job: PipelineJob = {
      jobId,
      type: "audiences",
      status: "pending",
      userId,
      startedAt: new Date().toISOString(),
      pipelineRunId,
    };
    await setJob(job);

    // Schedule QStash polling (fire-and-forget — upload already succeeded)
    try {
      await schedulePollingJob({
        jobId,
        pipelineRunId,
        userId,
        dataSource,
      });
    } catch (error) {
      captureApiError(error, { route: "/api/pipeline", method: "POST" });
    }

    return NextResponse.json(
      { jobId, pipelineRunId, status: "pending" as const },
      { status: 202 },
    );
  } catch (error) {
    captureApiError(error, { route: "/api/pipeline", method: "POST" });
    return NextResponse.json(
      { error: "Failed to run pipeline" },
      { status: 502 },
    );
  }
}
