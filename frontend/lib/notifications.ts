import { Resend } from "resend";
import { clerkClient } from "@clerk/nextjs/server";

function escapeHtml(str: string): string {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export const _internal = {
  getResendClient: () => new Resend(process.env.RESEND_API_KEY),
  getClerkClient: () => clerkClient(),
};

export async function sendPipelineCompletionEmail(
  userId: string,
  dashboardUrl: string,
): Promise<void> {
  const clerk = await _internal.getClerkClient();
  const user = await clerk.users.getUser(userId);

  const firstName = user.firstName || "there";
  const safeName = escapeHtml(firstName);
  const email = user.emailAddresses[0]?.emailAddress;

  if (!email) {
    console.log(
      `[notifications] No email found for user ${userId}, skipping`,
    );
    return;
  }

  const resend = _internal.getResendClient();

  try {
    const { error } = await resend.emails.send({
      from: process.env.RESEND_FROM_EMAIL!,
      to: email,
      subject: "Your leads are ready — B2B Dashboard",
      html: `<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 600px; margin: 0 auto; padding: 40px 20px;">
  <h1 style="font-size: 24px; color: #111; margin-bottom: 16px;">Hi ${safeName},</h1>
  <p style="font-size: 16px; color: #333; line-height: 1.5; margin-bottom: 24px;">
    Your ICP leads have finished processing and are ready to view!
  </p>
  <a href="${dashboardUrl}/dashboard/audiences"
     style="display: inline-block; padding: 12px 24px; background: #000; color: #fff; text-decoration: none; border-radius: 6px; font-size: 16px; font-weight: 500;">
    View Your Leads
  </a>
  <p style="font-size: 14px; color: #666; margin-top: 32px;">
    — The B2B Dashboard Team
  </p>
</div>`,
    });

    if (error) {
      console.error("[notifications] Resend email failed:", error);
    }
  } catch (err) {
    console.error("[notifications] Resend email error:", err);
  }
}
