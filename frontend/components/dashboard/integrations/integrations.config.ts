import { faSalesforce, faHubspot, faMeta } from "@fortawesome/free-brands-svg-icons";
import { faCircleNodes, faEnvelope, faPlug } from "@fortawesome/free-solid-svg-icons";
import type { IconDefinition } from "@fortawesome/fontawesome-svg-core";

export interface IntegrationCardConfig {
  name: string;
  subtitle: string;
  description: string;
  icon: IconDefinition;
  brandColor: string;
  authUrl?: string;
}

export const INTEGRATIONS: Record<string, IntegrationCardConfig> = {
  salesforce: {
    name: "Salesforce",
    subtitle: "CRM Integration",
    description:
      "Push AI-scored leads directly to your Salesforce CRM with enriched data, messaging analysis, and outreach recommendations.",
    icon: faSalesforce,
    brandColor: "#1798c1",
    authUrl: "/api/integrations/salesforce/auth",
  },
  hubspot: {
    name: "HubSpot",
    subtitle: "CRM & Marketing",
    description: "Sync leads and marketing data with HubSpot CRM.",
    icon: faHubspot,
    brandColor: "#ff7a59",
  },
  email: {
    name: "Email",
    subtitle: "Messaging Analysis",
    description: "Analyze email conversations to generate recommended approaches, messaging flows, and likely objections for each lead.",
    icon: faEnvelope,
    brandColor: "#EA4335",
  },
  meta: {
    name: "Meta Ads",
    subtitle: "Custom Audiences",
    description: "Push hashed audience lists to Meta Ads for targeted campaigns.",
    icon: faMeta,
    brandColor: "#1877F2",
  },
  mcp: {
    name: "MCP",
    subtitle: "AI Agent Protocol",
    description: "Expose your data through the Model Context Protocol for AI agent integrations.",
    icon: faPlug,
    brandColor: "#6366f1",
  },
  restApi: {
    name: "REST API",
    subtitle: "Custom Integration",
    description: "Build custom integrations using our REST API.",
    icon: faCircleNodes,
    brandColor: "#1e3050",
  },
};
