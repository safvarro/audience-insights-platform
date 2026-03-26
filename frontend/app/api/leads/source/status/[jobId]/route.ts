import { NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { getJob } from "@/lib/redis";

// After 20 minutes with no update, treat a pending job as timed out so the UI
// can offer a retry. Covers cases where QStash never delivered or the webhook
// crashed before writing status back.
const STALE_AFTER_MS = 20 * 60 * 1000;

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ jobId: string }> },
) {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { jobId } = await params;
  const job = await getJob(jobId);

  if (!job || job.userId !== userId) {
    return NextResponse.json({ error: "Job not found" }, { status: 404 });
  }

  if (
    job.status === "pending" &&
    Date.now() - Date.parse(job.startedAt) > STALE_AFTER_MS
  ) {
    return NextResponse.json({
      ...job,
      status: "error" as const,
      error: "Job timed out",
    });
  }

  return NextResponse.json(job);
}
