export const EMPTY_STATE_MESSAGES = {
  selectAudience: "Select an audience to view data",
  dataNotAvailable: "Not Available",
  noData: "No data available",
  loading: "Loading...",
  selectAudienceCharacteristics: "Select an audience to view characteristics",
  selectAudienceKeySignals: "Select an audience to view key signals",
  selectAudienceMessaging: "Select an audience to view recommended messaging",
  selectAudienceTrends: "Select an audience to view trends",
  selectAudienceDemographics: "Select an audience to view age & gender data",
  selectAudienceEducation: "Select an audience to view education data",
  selectAudienceIncome: "Select an audience to view income data",
  selectAudienceHousehold: "Select an audience to view household data",
  selectAudienceMarital: "Select an audience to view marital status",
  selectAudienceInterests: "Select an audience to view interests",
  selectAudienceCharitable: "Select an audience to view charitable behavior",
  selectAudienceTraits: "Select an audience to view trait analysis",
  selectAudienceOverlap: "Select an audience to view overlap data",
  selectAudienceStadiumDistance: "Select an audience to view stadium distance data",
  trendsComingSoon: "Trends data coming soon...",
  trendsNoData: "No trends data available for this date range",
  leadScoringMessaging: "Data not available (Insufficient data)",
  leadScoringObjections: "Data not available (Insufficient data)",
  leadScoringApproach: "Detailed recommendations not available (Insufficient data)",
} as const;

export const KEY_SIGNALS_DESCRIPTION =
  "Key traits that distinguish this audience from the general population.";

export const ERROR_MESSAGES = {
  failedToLoadAudience: "Failed to load audience data. Please try again later.",
  networkError: "Network error: Unable to reach the server.",
  categoryRequired: "Category is required",
} as const;
