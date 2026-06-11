import { getDomainMapping, isValidDataSource } from "@/lib/auth";
import { auth, clerkClient } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";
import { captureApiError } from "@/lib/sentry";

export async function POST() {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "not_authenticated" }, { status: 401 });
  }

  // Already provisioned
  const existingDataSource = sessionClaims?.metadata?.dataSource;
  if (existingDataSource && isValidDataSource(existingDataSource)) {
    return NextResponse.json({ status: "already_provisioned", dataSource: existingDataSource });
  }

  // Get user's email from Clerk
  const clerk = await clerkClient();
  const user = await clerk.users.getUser(userId);
  const email = user.primaryEmailAddress?.emailAddress;

  if (!email) {
    return NextResponse.json({ error: "no_email" }, { status: 400 });
  }

  // Check if email domain qualifies for auto-provisioning
  const mapping = await getDomainMapping(email);

  if (!mapping) {
    return NextResponse.json({ error: "no_data_source" }, { status: 403 });
  }

  const dataSource = mapping.data_source_name;
  const featureAccess = mapping.default_feature_access ?? undefined;

  try {
    await clerk.users.updateUserMetadata(userId, {
      publicMetadata: { dataSource, ...(featureAccess && { featureAccess }) },
    });
    return NextResponse.json({ status: "provisioned", dataSource });
  } catch (error) {
    captureApiError(error, { route: "/api/auth/provision-user", method: "POST" });
    return NextResponse.json({ error: "provisioning_failed" }, { status: 500 });
  }
}
