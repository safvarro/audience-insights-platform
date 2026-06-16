"use client";

import { useSearchParams } from "next/navigation";
import { SignOutButton } from "@clerk/nextjs";
import { Suspense } from "react";

function UnauthorizedContent() {
  const searchParams = useSearchParams();
  const reason = searchParams.get("reason");

  const getMessage = () => {
    switch (reason) {
      case "no_data_source":
        return "Your account does not have a data source assigned. Please contact your administrator to get access.";
      case "provisioning_failed":
        return "We encountered an error setting up your account. Please try signing out and signing in again.";
      case "no_email":
        return "We could not verify your email address. Please ensure your account has a verified email.";
      default:
        return "You do not have permission to access this resource.";
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background p-4">
      <div className="w-full max-w-md space-y-6 rounded-md border border-border bg-card p-8 shadow-sm">
        <div className="space-y-2 text-center">
          <h1 className="text-2xl font-bold text-foreground">Access Denied</h1>
          <p className="text-muted-foreground">{getMessage()}</p>
        </div>

        <div className="space-y-4">
          <div className="rounded-md bg-muted p-4">
            <h2 className="mb-2 text-sm font-medium text-foreground">
              What to do next:
            </h2>
            <ul className="list-inside list-disc space-y-1 text-sm text-muted-foreground">
              <li>Contact your administrator to request access</li>
              <li>Make sure you are using the correct account</li>
              <li>Try signing out and signing in again</li>
            </ul>
          </div>

          <SignOutButton>
            <button className="w-full rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90">
              Sign Out
            </button>
          </SignOutButton>
        </div>
      </div>
    </div>
  );
}

export default function UnauthorizedPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center">
          <div className="text-muted-foreground">Loading...</div>
        </div>
      }
    >
      <UnauthorizedContent />
    </Suspense>
  );
}
