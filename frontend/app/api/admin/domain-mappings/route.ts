import { ForbiddenError, requireAdmin, UnauthorizedError } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { captureApiError } from "@/lib/sentry";
import { NextResponse } from "next/server";

export interface DomainMappingItem {
  id: number;
  domain: string;
  data_source_name: string;
  default_feature_access: Record<string, boolean> | null;
  created_at: string;
}

export type DomainMappingsResponse = DomainMappingItem[];

export async function GET() {
  try {
    await requireAdmin();
  } catch (error) {
    if (error instanceof UnauthorizedError) {
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
    }
    if (error instanceof ForbiddenError) {
      return NextResponse.json({ error: "Forbidden" }, { status: 403 });
    }
    throw error;
  }

  try {
    const response = await backendFetch(
      `${process.env.EXTERNAL_API_BASE_URL}/api/admin/domain-mappings`
    );

    if (!response.ok) {
      throw new Error(`Upstream API error: ${response.status}`);
    }

    const data: DomainMappingsResponse = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/admin/domain-mappings", method: "GET" });
    return NextResponse.json(
      { error: "Failed to fetch domain mappings" },
      { status: 500 }
    );
  }
}

export async function POST(request: Request) {
  try {
    await requireAdmin();
  } catch (error) {
    if (error instanceof UnauthorizedError) {
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
    }
    if (error instanceof ForbiddenError) {
      return NextResponse.json({ error: "Forbidden" }, { status: 403 });
    }
    throw error;
  }

  try {
    const body = await request.json();
    const response = await backendFetch(
      `${process.env.EXTERNAL_API_BASE_URL}/api/admin/domain-mappings`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    );

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      return NextResponse.json(
        { error: errorBody.detail || "Failed to create domain mapping" },
        { status: response.status }
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/admin/domain-mappings", method: "POST" });
    return NextResponse.json(
      { error: "Failed to create domain mapping" },
      { status: 500 }
    );
  }
}
