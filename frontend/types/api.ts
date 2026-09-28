// Categories API Response
export interface CategoriesResponse {
  categories: string[];
  count: number;
  details: Record<string, number>;
}

// Audience API Response
export interface AudienceData {
  name: string;
  purchases: number;
  revenue: number;
}

// Personas API Response
export interface PersonaData {
  name: string;
  description: string;
  audience: string;
  segment: string;
  purchases: number;
  revenue: number;
  buyers?: number;
}

export interface PersonasResponse {
  segment: string;
  segment_totals: { purchases: number; revenue: number; buyers: number };
  personas: PersonaData[];
}

// ICP API Response
export interface KeyTrait {
  lift: number;
  name: string;
  value: string;
  domain: string;
  insight: string;
  cluster_hash: string;
}

export interface PersonaExpressions {
  reach: string;
  balanced: string;
  precision: string;
}

export interface DecisionMakerSignal extends KeyTrait {
  signal_layer: string;
}

export interface Persona {
  name: string;
  key_traits: KeyTrait[];
  description: string;
  expressions: PersonaExpressions;
  decision_maker_signals?: DecisionMakerSignal[];
}

export interface Cluster {
  lift: number;
  domain: string;
  cluster_hash: string;
  name: string;
  value: string;
  world_prevalence: number;
  under_represented: boolean;
  audience_prevalence: number;
  insight?: string;
}

export interface DistinctiveTrait {
  lift: number;
  name: string;
  value: string;
  domain: string;
  cluster_hash: string;
  world_percent: number;
  audience_percent: number;
}

export interface ExclusionSignal {
  name: string;
  value: string;
  domain: string;
  insight: string;
  inverse_lift: number;
}

export type DistinctiveTraitDescriptions = Record<string, string>;

export interface ICPAnalysis {
  summary: string;
  exclusion_signals: ExclusionSignal[];
  top_distinctive_traits: DistinctiveTrait[];
  top_distinctive_traits_descriptions?: DistinctiveTraitDescriptions;
  decision_maker_traits?: KeyTrait[];
}

// Distribution types for enriched insights
export interface DistributionItem {
  count: number;
  percentage: string;
}

// Financial insights
export interface FinancialInsights {
  investor_rate: string;
  credit_ratings: Record<string, DistributionItem>;
  donation_sizes: Record<string, DistributionItem>;
  most_common_income: [string, number];
  income_distribution: Record<string, DistributionItem>;
  charitable_donor_rate: string;
  credit_card_ownership: string;
}

// Household insights
export interface HouseholdInsights {
  home_ownership_rate: string;
  most_common_net_worth: [string, number];
  families_with_children: string;
  net_worth_distribution: Record<string, DistributionItem>;
  household_income_distribution: Record<string, DistributionItem>;
}

// Interest insights
export interface InterestInsights {
  top_interests: Record<string, DistributionItem>;
  most_popular_interest: [string, number];
  total_unique_interests: number;
}

// Lifestyle insights
export interface LifestyleInsights {
  investors: string;
  pet_ownership: string;
  health_conscious: string;
  vacation_travelers: string;
}

// Political insights
export interface PoliticalInsights {
  party_affiliations: Record<string, DistributionItem>;
  most_common_affiliation: [string, number];
  political_contributor_rate: string;
}

// Age category insights
export interface AgeCategoryItem {
  count: number;
  percentage: string;
}

export interface GenerationItem {
  count: number;
  avg_age: number;
  age_range: string;
  percentage: string;
}

// Demographics insights
export interface DemographicsInsights {
  religions: Record<string, DistributionItem>;
  age_insights: {
    by_generation: Record<string, GenerationItem>;
    by_age_category: Record<string, AgeCategoryItem>;
    average_age_estimate: number;
  };
  ethnic_groups: Record<string, DistributionItem>;
  marital_status: Record<string, DistributionItem>;
  education_levels: Record<string, DistributionItem>;
  gender_distribution: Record<string, DistributionItem>;
  most_common_education: [string, number];
  most_common_generation: [string, number];
}

// Firmographics insights
export interface FirmographicsInsights {
  most_common_category: [string, number];
  specific_occupations: Record<string, DistributionItem>;
  occupation_categories: Record<string, DistributionItem>;
}

// Behavioral insights
export interface BehavioralInsights {
  charitable_behavior: {
    active_donor_rate: string;
    donation_frequency: Record<string, DistributionItem>;
    most_supported_cause: [string, number];
    top_causes_supported: Record<string, DistributionItem>;
  };
}

// Purchase behavior
export interface PurchaseBehavior {
  top_purchases: Record<string, DistributionItem>;
  most_common_purchase: [string, number];
}

// Content consumption
export interface ContentConsumption {
  avid_reader_rate: string;
  top_reading_topics: Record<string, DistributionItem>;
  magazine_subscriber_rate: string;
}

// Enriched insights summary
export interface EnrichedInsightsSummary {
  workflow_id?: string;
  tool_trace_id?: string;
  total_profiles: number;
}

// Full enriched insights
export interface EnrichedInsights {
  summary: EnrichedInsightsSummary;
  financial: FinancialInsights;
  household: HouseholdInsights;
  interests: InterestInsights;
  lifestyle: LifestyleInsights;
  political: PoliticalInsights;
  behavioral: BehavioralInsights;
  demographics: DemographicsInsights;
  firmographics: FirmographicsInsights;
  purchase_behavior: PurchaseBehavior;
  content_consumption: ContentConsumption;
  // B2B-specific fields (present when segment is B2B)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [key: string]: any;
}

// Resolution metrics
export interface ResolutionMetrics {
  resolved?: number;
  resolution_rate: number;
  total_identifiers?: number;
  // B2B-specific fields
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [key: string]: any;
}

// Merchandise/F&B Affinity from API
export interface AffinityResponse {
  purchased_percentage: number;
  did_not_purchase_percentage: number;
  buyers_count: number;
  avg_order_value: number;
}

// Audience Overlap from API
export interface AudienceOverlapResponse {
  persona_name: string;
  overlap_percentage: number;
}

// Messaging Recommendations from API
export interface MessageFlowStepResponse {
  stage: string;
  description: string;
}

export interface MessageFlowResponse {
  summary: string;
  stages: MessageFlowStepResponse[];
}

export interface LikelyObjectionResponse {
  objection: string;
  percentage: number;
}

export interface PurchaseMotivationResponse {
  motivation: string;
  percentage: number;
}

export interface MessagingRecommendationsResponse {
  message_flow: MessageFlowResponse;
  purchase_motivations: PurchaseMotivationResponse[];
  likely_objections: LikelyObjectionResponse[];
}

// Stadium distance data
export interface StadiumDistanceData {
  stadium_name: string;
  stadium_address: string;
  distance_ranges: Record<string, { count: number; percentage: string }>;
  without_distance: number;
  with_valid_distance: number;
  total_in_category: number;
  min_distance_miles: number;
  max_distance_miles: number;
  mean_distance_miles: number;
  median_distance_miles: number;
}

// Full ICP Data response
export interface ICPData {
  category: string;
  workflow_id: string;
  csv_key: string;
  personas: Persona[];
  clusters: Cluster[];
  icp_analysis: ICPAnalysis;
  enriched_insights: EnrichedInsights;
  resolution_metrics: ResolutionMetrics;
  market_context: string;
  created_at: string;
  updated_at: string;
  // New analytics fields
  merchandise_affinity?: AffinityResponse;
  food_beverage_affinity?: AffinityResponse;
  upsell_likelihood?: Record<string, string>;
  cross_sell_likelihood?: Record<string, string>;
  audience_overlap?: AudienceOverlapResponse[];
  messaging_recommendations?: MessagingRecommendationsResponse;
  sports_affinity?: Record<string, string>;
  stadium_distance_data?: Record<string, StadiumDistanceData>;
  hq_distance_data?: Record<string, StadiumDistanceData>;
  has_enriched_insights?: boolean;
  pipeline_run_id?: string;
  persona_generation_source?: "ai_generated" | "pipeline_run";
}

export interface CategoryMetadata {
  category: string;
  workflow_id: string;
  created_at: string;
  has_enriched_insights: boolean;
  pipeline_run_id: string;
  persona_generation_source: "ai_generated" | "pipeline_run";
}

// Messaging Recommendation types
export interface MessageFlowStep {
  title: string;
  description: string;
  isConversion?: boolean;
}

export interface PurchaseMotivation {
  text: string;
  conversationPercentage: number;
}

export interface LikelyObjection {
  text: string;
  conversationPercentage: number;
}

export interface MessagingRecommendation {
  messageFlow: MessageFlowStep[];
  purchaseMotivations: PurchaseMotivation[];
  likelyObjections: LikelyObjection[];
}

// Revenue Trends API Response
export interface TrendPeriodCategory {
  revenue: number;
  purchases: number;
  avg_per_purchase: number;
}

export interface TrendPeriod {
  period: string;
  start_date: string;
  end_date: string;
  total_revenue: number;
  total_purchases: number;
  avg_revenue_per_purchase: number;
  by_category: Record<string, TrendPeriodCategory>;
}

export interface TrendsSummary {
  total_revenue: number;
  total_purchases: number;
  avg_revenue_per_purchase: number;
  categories_count: number;
  periods_count: number;
}

export interface TrendsDateRange {
  start: string;
  end: string;
  granularity: string;
  category_filter: string | null;
}

export interface RevenueTrendsResponse {
  date_range: TrendsDateRange;
  summary: TrendsSummary;
  trends: TrendPeriod[];
}

// Leads API Response
export interface LeadData {
  person_id: string;
  category: string;
  name: string[];
  email: string[] | null;
  phone: string[] | null;
}

// Audience Analytics types
export interface AffinityData {
  purchasedPercent: number;
  buyers: number;
  avgOrder: number;
}

export interface UpsellCategoryData {
  name: string;
  percentage: number;
}

export interface AudienceAnalytics {
  merchandise: AffinityData;
  foodBeverage: AffinityData;
  upsellCategories: UpsellCategoryData[];
}

// Prospects API Response — messaging_flow structured types
export interface ProspectMessageFlowStep {
  stage: string;
  description: string;
}
export interface ProspectPurchaseMotivation {
  motivation: string;
  percentage: number;
}
export interface ProspectLikelyObjection {
  objection: string;
  percentage: number;
}
export interface ProspectMessagingFlow {
  message_flow: ProspectMessageFlowStep[];
  purchase_motivations: ProspectPurchaseMotivation[];
  likely_objections: ProspectLikelyObjection[];
}

export interface ProspectData {
  id: number;
  first_name: string;
  last_name: string;
  title: string;
  company_name: string;
  email: string | null;
  email1?: string | null;
  email2?: string | null;
  email3?: string | null;
  mobile_phone: string | null;
  corporate_phone: string | null;
  phone?: string | null;
  phone1?: string | null;
  phone2?: string | null;
  phone3?: string | null;
  category: string;
  persona?: string | null;
  best_segment_score: number;
  messaging_flow: ProspectMessagingFlow | null;
  description: string;
  created_at: string;
  is_contacted?: boolean;
  is_deleted?: boolean;
  lead_source?: string;
  city?: string | null;
  state?: string | null;
  county?: string | null;
  zip?: string | null;
  cbsa?: string | null;
  entity_type?: "person" | "business";
  // Person enrichment blobs
  demographic?: Record<string, unknown> | null;
  financial?: Record<string, unknown> | null;
  household?: Record<string, unknown> | null;
  lifestyle?: Record<string, unknown> | null;
  political?: Record<string, unknown> | null;
  purchase?: Record<string, unknown> | null;
  interest?: Record<string, unknown> | null;
  content?: Record<string, unknown> | null;
  intent?: Record<string, unknown> | null;
  affinity?: Record<string, unknown> | null;
  employment?: Record<string, unknown> | null;
  // Business enrichment blobs
  website?: string | null;
  social?: Record<string, unknown> | null;
  about?: Record<string, unknown> | null;
  appstore?: Record<string, unknown> | null;
  digital?: Record<string, unknown> | null;
  funding?: Record<string, unknown> | null;
  hiring?: Record<string, unknown> | null;
  industry?: Record<string, unknown> | null;
  techstack?: Record<string, unknown> | null;
}

// --- Pipeline Job State (stored in Redis) ---

export type PipelineJobType = "audiences" | "lead-scoring" | "source-leads";
export type PipelineJobStatus = "pending" | "processing" | "done" | "error";

export interface PipelineJob {
  jobId: string;
  type: PipelineJobType;
  status: PipelineJobStatus;
  userId: string;
  startedAt: string;
  finishedAt?: string;
  error?: string;
  // Audiences-specific
  pipelineRunId?: string;
  // Lead-scoring-specific
  count?: number;
  details?: Record<string, number>;
  // Source-leads-specific
  category?: string;
  personaName?: string;
  limit?: number;
}

export interface StartPipelineResponse {
  jobId: string;
  /** "pending" in QStash mode; "done" | "error" in direct-call mode. */
  status: PipelineJobStatus;
  count?: number;
  error?: string;
}
