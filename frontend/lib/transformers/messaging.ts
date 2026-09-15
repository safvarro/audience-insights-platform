import type {
  ICPData,
  MessageFlowStep,
  PurchaseMotivation,
  LikelyObjection,
} from "@/types/api";

export function transformMessageFlow(
  icpData: ICPData | undefined,
): MessageFlowStep[] {
  const messageFlow = icpData?.messaging_recommendations?.message_flow;
  if (!Array.isArray(messageFlow?.stages)) return [];

  return messageFlow.stages.map((step, index, arr) => ({
    title: step.stage,
    description: step.description,
    isConversion: index === arr.length - 1,
  }));
}

export function extractMessageFlowSummary(
  icpData: ICPData | undefined,
): string | null {
  return icpData?.messaging_recommendations?.message_flow?.summary ?? null;
}

export function transformPurchaseMotivations(
  icpData: ICPData | undefined,
): PurchaseMotivation[] {
  const motivations = icpData?.messaging_recommendations?.purchase_motivations;
  if (!Array.isArray(motivations)) return [];

  return motivations
    .map((item) => ({
      text: item.motivation,
      conversationPercentage: item.percentage,
    }))
    .sort((a, b) => b.conversationPercentage - a.conversationPercentage);
}

export function transformLikelyObjections(
  icpData: ICPData | undefined,
): LikelyObjection[] {
  const objections = icpData?.messaging_recommendations?.likely_objections;
  if (!Array.isArray(objections)) return [];

  return objections
    .map((obj) => ({
      text: `"${obj.objection}"`,
      conversationPercentage: obj.percentage,
    }))
    .sort((a, b) => b.conversationPercentage - a.conversationPercentage);
}
