"use client";

import { AlertCircle, X } from "lucide-react";
import { usePushNotification } from "@/components/providers/push-notification-context";

export function PushNotificationOverlay() {
  const { notification, dismissNotification, isLoading } =
    usePushNotification();

  // Don't render if no notification and not loading
  if (!notification && !isLoading) {
    return null;
  }

  // Determine trigger label - default to "Auto-push" if loading without notification
  const trigger = notification?.trigger || "Auto-push";

  // Build content based on state
  let content: string;

  if (isLoading) {
    // Loading state: show "Sending N leads..."
    const total = notification?.result.total || 0;
    content = `Sending ${total} leads...`;
  } else if (notification) {
    // Result state: show created/enriched/skipped/failed counts
    const { result } = notification;
    const parts: string[] = [];

    // ENRH-04: Show Created / Enriched / Skipped / Failed breakdown
    parts.push(`${result.successful} created`);
    if (result.enriched > 0) {
      parts.push(`${result.enriched} enriched`);
    }
    if (result.skipped > 0) {
      parts.push(`${result.skipped} skipped`);
    }
    if (result.failed > 0) {
      parts.push(`${result.failed} failed`);
    }

    content = parts.join(" · ");
  } else {
    // Shouldn't reach here, but fallback
    content = "Processing...";
  }

  return (
    <div className="fixed bottom-4 right-4 z-50">
      <div className="bg-white border rounded-lg shadow-lg p-4 min-w-[320px] max-w-[400px]">
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1">
            <span className="font-medium">{trigger}</span>
            <span className="text-muted-foreground"> — </span>
            <span className="text-sm">{content}</span>
          </div>
          {!isLoading && (
            <button
              onClick={dismissNotification}
              className="inline-flex items-center justify-center rounded-md text-sm font-medium transition-colors hover:bg-accent hover:text-accent-foreground h-6 w-6 shrink-0"
              aria-label="Dismiss notification"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
        {!isLoading && notification?.result.customFieldsWarning && (
          <div className="flex items-start gap-2 mt-2 p-2 bg-amber-50 text-amber-700 rounded text-xs">
            <AlertCircle className="h-3 w-3 shrink-0 mt-0.5" />
            <span>{notification.result.customFieldsWarning}</span>
          </div>
        )}
      </div>
    </div>
  );
}
