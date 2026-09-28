import { Suspense } from "react";
import { hasFeatureAccess } from "@/lib/auth";
import { FeatureLocked } from "@/components/ui/feature-locked";
import { ChatPageClient } from "@/components/dashboard/ai-chat";
import { ChatHistoryLoading } from "@/components/dashboard/ai-chat";

export default async function AIChatPage() {
  const canAccess = await hasFeatureAccess("ai-chat");

  if (!canAccess) {
    return <FeatureLocked featureName="AI Chat" />;
  }

  return (
    <Suspense fallback={<ChatHistoryLoading />}>
      <ChatPageClient />
    </Suspense>
  );
}
