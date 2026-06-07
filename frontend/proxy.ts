import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";
import { isValidDataSource } from "@/lib/auth";

const isPublicRoute = createRouteMatcher(["/", "/api/qstash/(.*)"]);
const isUnauthorizedRoute = createRouteMatcher(["/unauthorized"]);
const isProvisioningRoute = createRouteMatcher(["/provision", "/api/auth/provision-user"]);

export default clerkMiddleware(async (auth, request) => {
  // Allow public, unauthorized, and provisioning routes without checks
  if (isPublicRoute(request) || isUnauthorizedRoute(request) || isProvisioningRoute(request)) {
    return NextResponse.next();
  }

  // Protect all other routes - requires authentication
  const { sessionClaims } = await auth.protect();

  // Check if user has a valid data source (from publicMetadata via session token)
  const dataSource = sessionClaims?.metadata?.dataSource;

  if (!dataSource || !isValidDataSource(dataSource)) {
    // Redirect to provisioning page (client-side, will refresh token)
    const provisionUrl = new URL("/provision", request.url);
    provisionUrl.searchParams.set("redirect", request.nextUrl.pathname);
    return NextResponse.redirect(provisionUrl);
  }

  return NextResponse.next();
});

export const config = {
  matcher: [
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    "/(api|trpc)(.*)",
  ],
};
