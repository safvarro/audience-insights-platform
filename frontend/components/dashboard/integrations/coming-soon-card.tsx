import { IntegrationCard } from "./integration-card";
import type { IntegrationCardConfig } from "./integrations.config";

export function ComingSoonCard({ config }: { config: IntegrationCardConfig }) {
  return <IntegrationCard config={config} status="coming-soon" />;
}
