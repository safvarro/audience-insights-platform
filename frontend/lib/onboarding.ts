import type { DriveStep, Config } from "driver.js";

// Shared driver options for all tours
export const baseDriverConfig: Config = {
  showProgress: true,
  animate: true,
  allowClose: true,
  overlayClickBehavior: () => {},
  stagePadding: 4,
  popoverClass: "audience-theme",
};

export function getAudiencePipelineTourSteps(): DriveStep[] {
  return [
    {
      element: '[data-onboarding="audience-overview"]',
      popover: {
        title: "Your Audience Overview",
        description:
          "You have contacts in this audience. Here's a breakdown of who they are.",
        side: "bottom",
        align: "start",
      },
    },
    {
      element: '[data-onboarding="audience-traits"]',
      popover: {
        title: "Signal Traits",
        description:
          "See the traits and signals that define this audience — business characteristics, decision maker patterns, and more.",
        side: "top",
        align: "start",
      },
    },
    {
      element: '[data-onboarding="audience-demographics"]',
      popover: {
        title: "Explore the Data",
        description:
          "Dive into demographics, firmographics, and behavioral patterns of your audience.",
        side: "top",
        align: "start",
      },
    },
    {
      element: '[data-onboarding="leads-sidebar"]',
      popover: {
        title: "Find Matching Leads",
        description:
          "Ready to find leads that match this audience profile? Head to Leads to see your matches.",
        side: "right",
        align: "center",
      },
    },
  ];
}

export function getAudienceAITourSteps(): DriveStep[] {
  return [
    {
      element: '[data-onboarding="ai-audience-section"]',
      popover: {
        title: "AI-Created Audience",
        description:
          "You created this audience with AI Chat. Here are the signals that define it.",
        side: "bottom",
        align: "start",
      },
    },
    {
      element: '[data-onboarding="ai-audience-signals"]',
      popover: {
        title: "Your Audience Signals",
        description:
          "These signals describe your ideal customer profile — industry, size, behavior, and more.",
        side: "top",
        align: "start",
      },
    },
    {
      element: '[data-onboarding="leads-sidebar"]',
      popover: {
        title: "Find Leads",
        description:
          "Ready to find leads for this audience? Head to Leads to see your matches.",
        side: "right",
        align: "center",
      },
    },
  ];
}

export function getLeadsTourSteps(leadsCount: number): DriveStep[] {
  return [
    {
      element: '[data-onboarding="leads-grid"]',
      popover: {
        title: "Your Leads",
        description: `You have ${leadsCount} leads! These are your best matches ranked by AI scoring.`,
        side: "top",
        align: "center",
      },
    },
    {
      element: '[data-onboarding="leads-filters"]',
      popover: {
        title: "Filter & Sort",
        description:
          "Use filters to narrow down by category, contact status, or search by name.",
        side: "bottom",
        align: "start",
      },
    },
    {
      element: '[data-onboarding="leads-source-score"]',
      popover: {
        title: "Source and Score",
        description:
          "Find more leads or score leads you already have, in just a couple clicks.",
        side: "bottom",
        align: "end",
      },
    },
    {
      element: '[data-onboarding="ai-chat-sidebar"]',
      popover: {
        title: "Refine with AI",
        description:
          "Want different results? Go back to AI Chat to adjust your audience criteria.",
        side: "right",
        align: "center",
      },
    },
  ];
}
