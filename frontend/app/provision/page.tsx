"use client";

import { useUser } from "@clerk/nextjs";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, Suspense } from "react";

function ProvisionContent() {
  const { user, isLoaded } = useUser();
  const router = useRouter();
  const searchParams = useSearchParams();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isLoaded || !user) return;

    async function provision() {
      try {
        const res = await fetch("/api/auth/provision-user", { method: "POST" });
        const data = await res.json();

        if (data.error) {
          // Redirect to unauthorized with error reason
          router.replace(`/unauthorized?reason=${data.error}`);
          return;
        }

        // Refresh the session to get updated claims
        await user?.reload();

        // Redirect to original destination or dashboard
        const redirect = searchParams.get("redirect") || "/dashboard";
        const safeRedirect = redirect.startsWith("/") ? redirect : "/dashboard";
        router.replace(safeRedirect);
      } catch (err) {
        console.error("Provisioning error:", err);
        setError("An unexpected error occurred. Please try again.");
      }
    }

    provision();
  }, [isLoaded, user, router, searchParams]);

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="text-red-500">{error}</div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center">
      <div className="text-muted-foreground">Setting up your account...</div>
    </div>
  );
}

export default function ProvisionPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center">
          <div className="text-muted-foreground">Loading...</div>
        </div>
      }
    >
      <ProvisionContent />
    </Suspense>
  );
}
