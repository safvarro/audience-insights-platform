export {
  transformAgeDistribution,
  transformGenderDistribution,
  type AgeDataPoint,
  type GenderDataPoint,
} from "./demographics";

export { formatIncomeLevel, extractIncomeLevel } from "./income";

export {
  transformTraits,
  transformDecisionMakerSignals,
  transformSegmentDecisionMakerTraits,
  transformSegmentTraits,
  formatTraitName,
  type TransformedTrait,
  type TransformedSegmentTrait,
} from "./traits";

export {
  extractTopInterests,
  extractTopInterestsWithPercent,
  extractSportsInterests,
  sortDistributionByPercentage,
  type InterestWithPercent,
} from "./interests";

export {
  transformMessageFlow,
  transformPurchaseMotivations,
  transformLikelyObjections,
  extractMessageFlowSummary,
} from "./messaging";

export {
  transformB2BTraits,
  transformIndustries,
  transformRoleClusters,
  transformCompanySize,
  transformRevenueRange,
  transformAdSpend,
  transformHiringSignals,
} from "./b2b";
