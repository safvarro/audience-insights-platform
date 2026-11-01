import type { ICPData } from "@/types/api";

export interface TransformedTrait {
  rank: number;
  domain: string;
  name: string;
  value: string;
  insight: string;
  lift: number;
}

export interface TransformedSegmentTrait {
  rank: number;
  domain: string;
  name: string;
  value: string;
  lift: number;
  insight: string;
  audiencePrevalence: number;
  worldPrevalence: number;
  isUnderRepresented: boolean;
}

export function transformTraits(
  icpData: ICPData | undefined,
): TransformedTrait[] {
  const traits = icpData?.personas?.[0]?.key_traits;

  if (!traits || traits.length === 0) {
    return [];
  }

  return [...traits]
    .sort((a, b) => b.lift - a.lift)
    .map((trait, index) => ({
      rank: index + 1,
      domain: trait.domain.toUpperCase(),
      name: formatTraitName(trait.name),
      value: trait.value,
      insight: trait.insight,
      lift: trait.lift,
    }));
}

export function transformSegmentTraits(
  icpData: ICPData | undefined,
): TransformedSegmentTrait[] {
  const clusters = icpData?.clusters;

  if (!clusters || clusters.length === 0) {
    return [];
  }

  const overRepresented = [...clusters]
    .filter((c) => !c.under_represented)
    .sort((a, b) => b.lift - a.lift);

  const underRepresented = [...clusters]
    .filter((c) => c.under_represented)
    .sort((a, b) => a.lift - b.lift);

  let rank = 1;
  const result: TransformedSegmentTrait[] = [];

  for (const cluster of overRepresented) {
    result.push({
      rank: rank++,
      domain: cluster.domain.toUpperCase(),
      name: formatTraitName(cluster.name),
      value: cluster.value,
      lift: cluster.lift,
      insight: cluster.insight ?? "",
      audiencePrevalence: cluster.audience_prevalence,
      worldPrevalence: cluster.world_prevalence,
      isUnderRepresented: false,
    });
  }

  let underRank = 1;
  for (const cluster of underRepresented) {
    result.push({
      rank: underRank++,
      domain: cluster.domain.toUpperCase(),
      name: formatTraitName(cluster.name),
      value: cluster.value,
      lift: cluster.lift,
      insight: cluster.insight ?? "",
      audiencePrevalence: cluster.audience_prevalence,
      worldPrevalence: cluster.world_prevalence,
      isUnderRepresented: true,
    });
  }

  return result;
}

export function transformDecisionMakerSignals(
  icpData: ICPData | undefined,
): TransformedTrait[] {
  const signals = icpData?.personas?.[0]?.decision_maker_signals;

  if (!signals || signals.length === 0) {
    return [];
  }

  return [...signals]
    .sort((a, b) => b.lift - a.lift)
    .map((signal, index) => ({
      rank: index + 1,
      domain: signal.domain.toUpperCase(),
      name: formatTraitName(signal.name),
      value: signal.value,
      insight: signal.insight,
      lift: signal.lift,
    }));
}

export function transformSegmentDecisionMakerTraits(
  icpData: ICPData | undefined,
): TransformedTrait[] {
  const traits = icpData?.icp_analysis?.decision_maker_traits;

  if (!traits || traits.length === 0) {
    return [];
  }

  return [...traits]
    .sort((a, b) => b.lift - a.lift)
    .map((trait, index) => ({
      rank: index + 1,
      domain: trait.domain.toUpperCase(),
      name: formatTraitName(trait.name),
      value: trait.value,
      insight: trait.insight,
      lift: trait.lift,
    }));
}

export function formatTraitName(name: string): string {
  return name.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}
