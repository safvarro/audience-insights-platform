export const AUDIENCE_COLORS = [
  "#6FD5F6",
  "#F6A6A6",
  "#A6A6F6",
  "#6FF6A6",
  "#F6C86F",
] as const;

export const UNKNOWN_COLOR = "#9CA3AF";

export function getAudienceColor(name: string, index: number): string {
  return name === "Unknown" ? UNKNOWN_COLOR : AUDIENCE_COLORS[index % AUDIENCE_COLORS.length];
}

export const DOMAIN_COLORS: Record<string, { bg: string; text: string }> = {
  FINANCIAL: { bg: "bg-amber-100", text: "text-amber-700" },
  AFFINITY: { bg: "bg-green-100", text: "text-green-700" },
  DEMOGRAPHIC: { bg: "bg-blue-100", text: "text-blue-700" },
  HOUSEHOLD: { bg: "bg-purple-100", text: "text-purple-700" },
  INTEREST: { bg: "bg-cyan-100", text: "text-cyan-700" },
  ABOUT: { bg: "bg-blue-100", text: "text-blue-700" },
  FUNDING: { bg: "bg-yellow-100", text: "text-yellow-700" },
  EMPLOYMENT: { bg: "bg-rose-100", text: "text-rose-700" },
  INDUSTRY: { bg: "bg-orange-100", text: "text-orange-700" },
  INTENT: { bg: "bg-violet-100", text: "text-violet-700" },
};

export const DEFAULT_DOMAIN_COLOR = { bg: "bg-gray-100", text: "text-gray-700" };

export const CHART_COLORS = {
  male: "bg-gray-500",
  female: "bg-blue-300",
  others: "bg-violet-400",
  maleHex: "#6B7280",
  femaleHex: "#93C5FD",
  othersHex: "#A78BFA",
} as const;

export const PROGRESS_BAR_COLORS = {
  blue: "bg-blue-300",
  green: "bg-green-300",
  purple: "bg-purple-300",
  amber: "bg-amber-300",
  red: "bg-red-300",
  yellow: "bg-yellow-300",
} as const;

export type ProgressBarColor = keyof typeof PROGRESS_BAR_COLORS;

export const CATEGORY_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  "Suite Lease": { bg: "bg-purple-100", text: "text-purple-700", border: "border-purple-300" },
  "Suite Rental": { bg: "bg-blue-100", text: "text-blue-700", border: "border-blue-300" },
  "Season Ticket": { bg: "bg-green-100", text: "text-green-700", border: "border-green-300" },
  "Corporate Sponsor": { bg: "bg-amber-100", text: "text-amber-700", border: "border-amber-300" },
  "Unknown": { bg: "bg-gray-100", text: "text-gray-700", border: "border-gray-300" },
};

export const DEFAULT_CATEGORY_COLOR = { bg: "bg-gray-100", text: "text-gray-700", border: "border-gray-300" };

export const PERSONA_COLOR = { bg: "bg-gray-100", text: "text-gray-700", border: "border-gray-300" };

const AUDIENCE_AI_STYLE = {
  avatarBg: "bg-[#81188C]",
  avatarText: "text-white",
  badgeBg: "bg-gradient-to-r from-[#81188C]/15 to-[#F17421]/15",
  badgeText: "text-[#81188C]",
  label: "Audience AI",
} as const;

export const LEAD_SOURCE_COLORS: Record<string, { avatarBg: string; avatarText: string; badgeBg: string; badgeText: string; label: string }> = {
  Audience: AUDIENCE_AI_STYLE,      // legacy
  AudienceAI: AUDIENCE_AI_STYLE,    // legacy camelCase
  "Audience AI": AUDIENCE_AI_STYLE, // actual API value
};

export const TRENDS_COLORS = {
  totalRevenue: "#374151", // gray-700 for the aggregate line
} as const;

export const DEFAULT_LEAD_SOURCE_COLOR = {
  avatarBg: "bg-indigo-100", avatarText: "text-indigo-600", badgeBg: "bg-gray-100", badgeText: "text-gray-600", label: "Uploaded"
};
