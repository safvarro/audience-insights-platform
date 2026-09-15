import { NextResponse } from "next/server";
import { sendPipelineCompletionEmail } from "@/lib/notifications";
import { verifyQStashSignature } from "@/lib/qstash";
import type { NotifyCompletionPayload } from "@/lib/qstash";
import { captureApiError } from "@/lib/sentry";

export async function POST(request: Request) {
  let rawBody: string;
  try {
    rawBody = await verifyQStashSignature(
      request,
      `${process.env.NEXT_PUBLIC_APP_URL}/api/qstash/notify-completion`,
    );
  } catch {
    return NextResponse.json({ error: "Invalid signature" }, { status: 401 });
  }

  const { userId } = JSON.parse(rawBody) as NotifyCompletionPayload;
  const dashboardUrl = process.env.NEXT_PUBLIC_APP_URL!;

  try {
    await sendPipelineCompletionEmail(userId, dashboardUrl);
  } catch (error) {
    captureApiError(error, { route: "/api/qstash/notify-completion", method: "POST" });
  }

  // Always 200 — notification is best-effort
  return NextResponse.json({ ok: true });
}
