import { NextRequest, NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";
import { isValidDataSource } from "@/lib/auth";
import { backendFetch } from "@/lib/jwt";
import { captureApiError } from "@/lib/sentry";

const EXTERNAL_API_BASE = process.env.EXTERNAL_API_BASE_URL!;

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> },
) {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const dataSource = sessionClaims?.metadata?.dataSource;

  if (!dataSource || !isValidDataSource(dataSource)) {
    return NextResponse.json(
      { error: "No data source assigned to user" },
      { status: 403 },
    );
  }

  const { path } = await params;
  const pathString = path.join("/");

  // Preserve %20 encoding - URLSearchParams.toString() converts spaces to '+'
  const searchParams = request.nextUrl.searchParams.toString().replace(/\+/g, "%20");
  const url = `${EXTERNAL_API_BASE}/${pathString}${searchParams ? `?${searchParams}` : ""}`;

  try {
    const response = await backendFetch(url, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        "Data-Source": dataSource,
      },
    });

    if (!response.ok) {
      const errorBody = await response.text();
      return NextResponse.json(
        { error: errorBody || response.statusText },
        { status: response.status },
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/proxy", method: "GET" });
    return NextResponse.json(
      { error: "Failed to fetch from external API" },
      { status: 502 },
    );
  }
}

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> },
) {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const dataSource = sessionClaims?.metadata?.dataSource;

  if (!dataSource || !isValidDataSource(dataSource)) {
    return NextResponse.json(
      { error: "No data source assigned to user" },
      { status: 403 },
    );
  }

  const { path } = await params;
  const pathString = path.join("/");
  // Preserve %20 encoding - URLSearchParams.toString() converts spaces to '+'
  const searchParams = request.nextUrl.searchParams.toString().replace(/\+/g, "%20");
  const url = `${EXTERNAL_API_BASE}/${pathString}${searchParams ? `?${searchParams}` : ""}`;

  try {
    const body = await request.json().catch(() => undefined);

    const response = await backendFetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Data-Source": dataSource,
      },
      body: body ? JSON.stringify(body) : undefined,
    });

    if (!response.ok) {
      const errorBody = await response.text();
      return NextResponse.json(
        { error: errorBody || response.statusText },
        { status: response.status },
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/proxy", method: "POST" });
    return NextResponse.json(
      { error: "Failed to fetch from external API" },
      { status: 502 },
    );
  }
}

export async function PATCH(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> },
) {
  const { userId, sessionClaims } = await auth();

  if (!userId) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const dataSource = sessionClaims?.metadata?.dataSource;

  if (!dataSource || !isValidDataSource(dataSource)) {
    return NextResponse.json(
      { error: "No data source assigned to user" },
      { status: 403 },
    );
  }

  const { path } = await params;
  const pathString = path.join("/");
  // Preserve %20 encoding - URLSearchParams.toString() converts spaces to '+'
  const searchParams = request.nextUrl.searchParams.toString().replace(/\+/g, "%20");
  const url = `${EXTERNAL_API_BASE}/${pathString}${searchParams ? `?${searchParams}` : ""}`;

  try {
    const body = await request.json().catch(() => undefined);

    const response = await backendFetch(url, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        "Data-Source": dataSource,
      },
      body: body ? JSON.stringify(body) : undefined,
    });

    if (!response.ok) {
      const errorBody = await response.text();
      return NextResponse.json(
        { error: errorBody || response.statusText },
        { status: response.status },
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    captureApiError(error, { route: "/api/proxy", method: "PATCH" });
    return NextResponse.json(
      { error: "Failed to fetch from external API" },
      { status: 502 },
    );
  }
}
