import { Client, Receiver } from "@upstash/qstash";

// QStash waits up to 15 minutes for the webhook to respond. Vercel Fluid Compute
// caps at ~13m (maxDuration=800), so 15m is a safe upper bound that lets Vercel
// reach its own ceiling first. Longer jobs will fail cleanly.
const WEBHOOK_TIMEOUT = "15m";

// We never want QStash to retry on failure — retries would re-invoke the
// (non-idempotent) backend and duplicate the sourcing. Webhook itself handles
// error reporting by writing job state to Redis.
const WEBHOOK_RETRIES = 0;

const qstashClient = new Client({ token: process.env.QSTASH_TOKEN! });

export const _internal = { getClient: () => qstashClient };

export interface SourceLeadsJobPayload {
  jobId: string;
  userId: string;
  dataSource: string;
  category: string;
  personaName: string;
  limit: number;
}

export async function scheduleSourceLeadsJob(
  payload: SourceLeadsJobPayload,
): Promise<void> {
  const client = _internal.getClient();
  await client.publishJSON({
    url: `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/run-source-leads`,
    body: payload,
    timeout: WEBHOOK_TIMEOUT,
    retries: WEBHOOK_RETRIES,
  });
}

// --- Pipeline Polling (Audiences) ---

const POLL_DELAY_SECONDS = 180; // 3 minutes between polls
const MAX_POLL_ATTEMPTS = 10; // ~30 minutes total

export interface PollPipelinePayload {
  jobId: string;
  pipelineRunId: string;
  userId: string;
  dataSource: string;
  attemptCount: number;
}

export interface NotifyCompletionPayload {
  jobId: string;
  userId: string;
}

export async function schedulePollingJob(
  payload: Omit<PollPipelinePayload, "attemptCount">,
): Promise<void> {
  const client = _internal.getClient();
  await client.publishJSON({
    url: `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/poll-pipeline`,
    body: { ...payload, attemptCount: 0 } satisfies PollPipelinePayload,
    delay: `${POLL_DELAY_SECONDS}s`,
    retries: WEBHOOK_RETRIES,
  });
}

export async function reschedulePollingJob(
  payload: PollPipelinePayload,
): Promise<boolean> {
  if (payload.attemptCount >= MAX_POLL_ATTEMPTS) {
    return false;
  }
  const client = _internal.getClient();
  await client.publishJSON({
    url: `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/poll-pipeline`,
    body: {
      ...payload,
      attemptCount: payload.attemptCount + 1,
    } satisfies PollPipelinePayload,
    delay: `${POLL_DELAY_SECONDS}s`,
    retries: WEBHOOK_RETRIES,
  });
  return true;
}

export async function scheduleNotifyJob(
  payload: NotifyCompletionPayload,
): Promise<void> {
  const client = _internal.getClient();
  await client.publishJSON({
    url: `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/notify-completion`,
    body: payload,
    retries: WEBHOOK_RETRIES,
  });
}

// --- Lead Scoring (long-running webhook) ---

export interface LeadScoringJobPayload {
  jobId: string;
  userId: string;
  dataSource: string;
  blobUrl: string;
}

export async function scheduleLeadScoringJob(
  payload: LeadScoringJobPayload,
): Promise<void> {
  const client = _internal.getClient();
  await client.publishJSON({
    url: `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/run-lead-scoring`,
    body: payload,
    timeout: WEBHOOK_TIMEOUT,
    retries: WEBHOOK_RETRIES,
  });
}

/**
 * Verify QStash webhook signature. Returns the raw body string on success.
 * Throws an Error with a message if verification fails.
 */
export async function verifyQStashSignature(
  request: Request,
  expectedUrl: string,
): Promise<string> {
  const signature = request.headers.get("upstash-signature");
  if (!signature) {
    throw new Error("Missing signature");
  }

  const rawBody = await request.text();

  const receiver = new Receiver({
    currentSigningKey: process.env.QSTASH_CURRENT_SIGNING_KEY!,
    nextSigningKey: process.env.QSTASH_NEXT_SIGNING_KEY!,
  });

  try {
    const isValid = await receiver.verify({
      body: rawBody,
      signature,
      url: expectedUrl,
    });
    if (!isValid) {
      throw new Error("Invalid signature");
    }
  } catch (error) {
    if (error instanceof Error && error.message === "Invalid signature") {
      throw error;
    }
    throw new Error("Invalid signature");
  }

  return rawBody;
}
