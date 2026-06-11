import { AudiencesPageClient } from "@/components/dashboard/audiences";
import { FeatureLocked } from "@/components/ui/feature-locked";
import { hasFeatureAccess } from "@/lib/auth";

export default async function AudiencesPage() {
  const canAccess = await hasFeatureAccess("audiences");

  if (!canAccess) {
    return <FeatureLocked featureName="Audiences" />;
  }

  return <AudiencesPageClient />;
}
