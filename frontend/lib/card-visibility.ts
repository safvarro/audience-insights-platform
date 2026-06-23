import type { ICPData } from "@/types/api";

// Overview section visibility helpers
export function hasUpsellData(icpData: ICPData | undefined): boolean {
  return (
    !!icpData?.upsell_likelihood &&
    Object.keys(icpData.upsell_likelihood).length > 0
  );
}

export function hasCrossSellData(icpData: ICPData | undefined): boolean {
  return (
    !!icpData?.cross_sell_likelihood &&
    Object.keys(icpData.cross_sell_likelihood).length > 0
  );
}

export function hasAudienceOverlapData(icpData: ICPData | undefined): boolean {
  return (
    Array.isArray(icpData?.audience_overlap) &&
    (icpData?.audience_overlap?.length ?? 0) > 0
  );
}

export function hasMerchandiseData(icpData: ICPData | undefined): boolean {
  return icpData?.merchandise_affinity?.purchased_percentage != null;
}

export function hasFBData(icpData: ICPData | undefined): boolean {
  return icpData?.food_beverage_affinity?.purchased_percentage != null;
}

// Demographics section visibility helpers
export function hasStadiumDistanceData(icpData: ICPData | undefined): boolean {
  const data = icpData?.stadium_distance_data;
  return !!data && Object.keys(data).length > 0;
}

export function hasFinancialData(icpData: ICPData | undefined): boolean {
  const income = icpData?.enriched_insights?.financial?.most_common_income;
  const homeOwnership =
    icpData?.enriched_insights?.household?.home_ownership_rate;
  return !!income || !!homeOwnership;
}

export function hasMaritalStatusData(icpData: ICPData | undefined): boolean {
  const maritalStatus = icpData?.enriched_insights?.demographics?.marital_status;
  return !!maritalStatus && Object.keys(maritalStatus).length > 0;
}

export function hasEducationData(icpData: ICPData | undefined): boolean {
  const education = icpData?.enriched_insights?.demographics?.education_levels;
  return !!education && Object.keys(education).length > 0;
}

export function hasInterestsData(icpData: ICPData | undefined): boolean {
  const topInterests = icpData?.enriched_insights?.interests?.top_interests;
  return !!topInterests && Object.keys(topInterests).length > 0;
}
