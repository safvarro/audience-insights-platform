import { ForbiddenError, requireAdmin, UnauthorizedError } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { captureApiError } from "@/lib/sentry";
import { NextResponse } from "next/server";

export interface DataSourceItem {
  id: number;
  name: string;
  display_name: string;
  description: string;
  organization_id: number;
  total_buyers: number;
  total_revenue: number;
  last_pipeline_run_at: string;
  created_at: string;
  geo_state: string | null;
  geo_city: string | null;
  geo_zip: string | null;
  geo_radius_miles: number | null;
}

export type DataSourcesResponse = DataSourceItem[];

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
      `${process.env.EXTERNAL_API_BASE_URL}/api/admin/data-sources`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    );

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      return NextResponse.json(
        { error: errorBody.detail || "Failed to create data source" },
        { status: response.status }
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/admin/data-sources", method: "POST" });
    return NextResponse.json(
      { error: "Failed to create data source" },
      { status: 500 }
    );
  }
}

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
      `${process.env.EXTERNAL_API_BASE_URL}/api/admin/data-sources`
    );

    if (!response.ok) {
      throw new Error(`Upstream API error: ${response.status}`);
    }

    const data: DataSourcesResponse = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/admin/data-sources", method: "GET" });
    return NextResponse.json(
      { error: "Failed to fetch data sources" },
      { status: 500 }
    );
  }
}
