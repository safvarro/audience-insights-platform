import { Redis } from "@upstash/redis";
import type { PipelineJob } from "@/types/api";

const JOB_TTL_SECONDS = 7200; // 2 hours

const redis = new Redis({
  url: process.env.UPSTASH_REDIS_REST_URL!,
  token: process.env.UPSTASH_REDIS_REST_TOKEN!,
});

export const _internal = { getClient: () => redis };

function jobKey(jobId: string): string {
  return `job:${jobId}`;
}

export async function setJob(job: PipelineJob): Promise<void> {
  const redis = _internal.getClient();
  await redis.set(jobKey(job.jobId), JSON.stringify(job), { ex: JOB_TTL_SECONDS });
}

export async function getJob(jobId: string): Promise<PipelineJob | null> {
  const redis = _internal.getClient();
  const raw = await redis.get<string>(jobKey(jobId));
  if (!raw) return null;
  // @upstash/redis auto-parses JSON strings, so raw may already be an object
  if (typeof raw === "object") return raw as unknown as PipelineJob;
  return JSON.parse(raw) as PipelineJob;
}

export async function updateJob(
  jobId: string,
  update: Partial<PipelineJob>,
): Promise<void> {
  const existing = await getJob(jobId);
  if (!existing) {
    console.warn(`[redis] jobId ${jobId} not found, cannot update`);
    return;
  }
  await setJob({ ...existing, ...update });
}
