import { DEFAULT_LEAD_SOURCE_COLOR, LEAD_SOURCE_COLORS } from "@/constants/colors";

export function getLeadSourceStyle(leadSource?: string) {
  if (leadSource && LEAD_SOURCE_COLORS[leadSource]) {
    return LEAD_SOURCE_COLORS[leadSource];
  }
  return DEFAULT_LEAD_SOURCE_COLOR;
}
