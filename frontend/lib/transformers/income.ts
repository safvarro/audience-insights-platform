import type { ICPData } from "@/types/api";

export function formatIncomeLevel(income: string): string {
  if (income === "GT_150K") {
    return ">$150K";
  }

  if (income.includes("_")) {
    const [min, max] = income.split("_");
    return `$${min}-$${max}`;
  }

  return income;
}

export function extractIncomeLevel(
  icpData: ICPData | undefined,
): string | null {
  const mostCommonIncome =
    icpData?.enriched_insights?.financial?.most_common_income;

  if (!mostCommonIncome) {
    return null;
  }

  const [income] = mostCommonIncome;
  return formatIncomeLevel(income);
}
