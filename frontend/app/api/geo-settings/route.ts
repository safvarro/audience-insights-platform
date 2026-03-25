import { auth, clerkClient } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";
import { captureApiError } from "@/lib/sentry";

export async function GET() {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const client = await clerkClient();
    const user = await client.users.getUser(userId);
    const geo = (user.privateMetadata?.geoSettings ?? {}) as Record<string, unknown>;

    return NextResponse.json({
      geo_state: (geo.geo_state as string) ?? null,
      geo_city: (geo.geo_city as string) ?? null,
      geo_zip: (geo.geo_zip as string) ?? null,
      geo_radius_miles: (geo.geo_radius_miles as number) ?? null,
    });
  } catch (error) {
    captureApiError(error, { route: "/api/geo-settings", method: "GET" });
    return NextResponse.json(
      { error: "Failed to fetch geo settings" },
      { status: 500 },
    );
  }
}

export async function PUT(request: Request) {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const body = await request.json();
    const { geo_state, geo_city, geo_zip, geo_radius_miles } = body as {
      geo_state?: string;
      geo_city?: string;
      geo_zip?: string;
      geo_radius_miles?: number;
    };

    const geoSettings = {
      geo_state: geo_state ?? null,
      geo_city: geo_city ?? null,
      geo_zip: geo_zip ?? null,
      geo_radius_miles: geo_radius_miles ?? null,
    };

    const client = await clerkClient();
    const user = await client.users.getUser(userId);

    await client.users.updateUserMetadata(userId, {
      privateMetadata: {
        ...user.privateMetadata,
        geoSettings,
      },
    });

    return NextResponse.json(geoSettings);
  } catch (error) {
    captureApiError(error, { route: "/api/geo-settings", method: "PUT" });
    return NextResponse.json(
      { error: "Failed to update geo settings" },
      { status: 500 },
    );
  }
}

export async function DELETE() {
  const { userId } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const client = await clerkClient();
    const user = await client.users.getUser(userId);

    await client.users.updateUserMetadata(userId, {
      privateMetadata: {
        ...user.privateMetadata,
        geoSettings: null,
      },
    });

    return NextResponse.json({ success: true });
  } catch (error) {
    captureApiError(error, { route: "/api/geo-settings", method: "DELETE" });
    return NextResponse.json(
      { error: "Failed to clear geo settings" },
      { status: 500 },
    );
  }
}
