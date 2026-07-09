"use client";

import * as Sentry from "@sentry/nextjs";
import { useUser } from "@clerk/nextjs";
import { useEffect } from "react";

export function SentryUserIdentifier() {
  const { user, isLoaded } = useUser();

  useEffect(() => {
    if (!isLoaded) return;

    if (user) {
      Sentry.setUser({
        id: user.id,
        email: user.primaryEmailAddress?.emailAddress,
      });
    } else {
      Sentry.setUser(null);
    }
  }, [user, isLoaded]);

  return null;
}
