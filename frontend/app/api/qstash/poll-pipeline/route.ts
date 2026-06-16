import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/jwt";
import { reschedulePollingJob, scheduleNotifyJob, verifyQStashSignature } from "@/lib/qstash";
import type { PollPipelinePayload } from "@/lib/qstash";
import { updateJob } from "@/lib/redis";
import { captureApiError } from "@/lib/sentry";

export async function POST(request: Request) {
  let rawBody: string;
  try {
    rawBody = await verifyQStashSignature(
      request,
      `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/poll-pipeline`,
    );
  } catch {
    return NextResponse.json({ error: "Invalid signature" }, { status: 401 });
  }

  const payload = JSON.parse(rawBody) as PollPipelinePayload;
  const { jobId, pipelineRunId, userId, dataSource, attemptCount } = payload;

  try {
    const response = await backendFetch(
      `${process.env.EXTERNAL_API_BASE_URL}/api/automation/pipeline_runs/${pipelineRunId}`,
      {
        headers: { "Data-Source": dataSource },
      },
    );

    if (!response.ok) {
      captureApiError(
        new Error(`Backend error for pipeline ${pipelineRunId}: ${response.status}`),
        { route: "/api/qstash/poll-pipeline", method: "POST" },
      );
      const rescheduled = await reschedulePollingJob(payload);
      if (!rescheduled) {
        await updateJob(jobId, {
          status: "error",
          finishedAt: new Date().toISOString(),
          error: "Pipeline status check timed out after max attempts",
        });
      }
      return NextResponse.json({ ok: true });
    }

    const statusData = await response.json();
    const isCompleted =
      statusData.status === "complete" || statusData.status === "completed";

    if (isCompleted) {
      await updateJob(jobId, {
        status: "done",
        finishedAt: new Date().toISOString(),
      });

      try {
        await scheduleNotifyJob({ jobId, userId });
      } catch (error) {
        captureApiError(error, { route: "/api/qstash/poll-pipeline", method: "POST" });
      }
    } else if (statusData.status === "failed") {
      await updateJob(jobId, {
        status: "error",
        finishedAt: new Date().toISOString(),
        error: statusData.message || "Pipeline failed",
      });
    } else {
      await updateJob(jobId, { status: "processing" });
      const rescheduled = await reschedulePollingJob(payload);
      if (!rescheduled) {
        await updateJob(jobId, {
          status: "error",
          finishedAt: new Date().toISOString(),
          error: "Pipeline still processing after max poll attempts",
        });
      }
    }
  } catch (error) {
    captureApiError(error, { route: "/api/qstash/poll-pipeline", method: "POST" });
    const rescheduled = await reschedulePollingJob(payload);
    if (!rescheduled) {
      await updateJob(jobId, {
        status: "error",
        finishedAt: new Date().toISOString(),
        error: error instanceof Error ? error.message : "Unexpected polling error",
      });
    }
  }

  // Always 200 to prevent QStash built-in retry
  return NextResponse.json({ ok: true });
}
