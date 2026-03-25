import { hasFeatureAccess } from "@/lib/auth";
import { FeatureLocked } from "@/components/ui/feature-locked";
import { AudienceDetailPageClient } from "@/components/dashboard/audiences";

export default async function AudienceDetailPage({
  params,
}: {
  params: Promise<{ type: string }>;
}) {
  const canAccess = await hasFeatureAccess("audiences");

  if (!canAccess) {
    return <FeatureLocked featureName="Audiences" />;
  }

  const { type } = await params;

  return <AudienceDetailPageClient type={type} />;
}
