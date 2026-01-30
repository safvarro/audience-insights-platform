import { ForbiddenError, requireAdmin, UnauthorizedError } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { captureApiError } from "@/lib/sentry";
import { NextResponse } from "next/server";

export async function PUT(
  request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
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
    const { id } = await params;
    const body = await request.json();
    const response = await backendFetch(
      `${process.env.EXTERNAL_API_BASE_URL}/api/admin/domain-mappings/${id}`,
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    );

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      return NextResponse.json(
        { error: errorBody.detail || "Failed to update domain mapping" },
        { status: response.status }
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/admin/domain-mappings/[id]", method: "PATCH" });
    return NextResponse.json(
      { error: "Failed to update domain mapping" },
      { status: 500 }
    );
  }
}

export async function DELETE(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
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
    const { id } = await params;
    const response = await backendFetch(
      `${process.env.EXTERNAL_API_BASE_URL}/api/admin/domain-mappings/${id}`,
      { method: "DELETE" }
    );

    if (!response.ok) {
      const errorBody = await response.json().catch(() => ({}));
      return NextResponse.json(
        { error: errorBody.detail || "Failed to delete domain mapping" },
        { status: response.status }
      );
    }

    return NextResponse.json({ success: true });
  } catch (error) {
    captureApiError(error, { route: "/api/admin/domain-mappings/[id]", method: "DELETE" });
    return NextResponse.json(
      { error: "Failed to delete domain mapping" },
      { status: 500 }
    );
  }
}
