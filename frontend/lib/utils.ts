import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { ProspectData } from "@/types/api";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function cleanPhoneNumber(phone: string): string {
  return phone.replace(/^'+/, "");
}

const CATEGORY_PRIORITY: string[] = [
  "single game",
  "group discount",
  "flex",
  "season",
];

export function sortCategories(categories: string[]): string[] {
  return [...categories].sort((a, b) => {
    const aLower = a.toLowerCase();
    const bLower = b.toLowerCase();
    if (aLower === "unknown") return 1;
    if (bLower === "unknown") return -1;
    const aIdx = CATEGORY_PRIORITY.indexOf(aLower);
    const bIdx = CATEGORY_PRIORITY.indexOf(bLower);
    if (aIdx !== -1 && bIdx !== -1) return aIdx - bIdx;
    if (aIdx !== -1) return -1;
    if (bIdx !== -1) return 1;
    return 0;
  });
}

export function collectContactValues(
  ...values: (string | null | undefined)[]
): string[] {
  return values.filter((v): v is string => v != null && v.trim() !== "");
}

export function resolveProspectContacts(prospect: ProspectData): {
  emails: string[];
  phones: string[];
} {
  const emails = collectContactValues(prospect.email1, prospect.email2, prospect.email3);
  const resolvedEmails = emails.length > 0 ? emails : collectContactValues(prospect.email);

  const phones = collectContactValues(prospect.phone1, prospect.phone2, prospect.phone3);
  const resolvedPhones =
    phones.length > 0
      ? phones
      : collectContactValues(prospect.mobile_phone, prospect.corporate_phone);

  return { emails: resolvedEmails, phones: resolvedPhones };
}

export function hasValidContactInfo(prospect: ProspectData): boolean {
  const { emails, phones } = resolveProspectContacts(prospect);
  return emails.length > 0 || phones.length > 0;
}

export function hasContent(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const trimmed = value.trim();
  return trimmed !== "" && trimmed !== "{}";
}

export function formatPhoneNumber(phone: string): string {
  const cleaned = cleanPhoneNumber(phone);
  const digits = cleaned.replace(/\D/g, "");
  if (digits.length === 10) {
    return `(${digits.slice(0, 3)}) ${digits.slice(3, 6)}-${digits.slice(6)}`;
  }
  if (digits.length === 11 && digits[0] === "1") {
    return `(${digits.slice(1, 4)}) ${digits.slice(4, 7)}-${digits.slice(7)}`;
  }
  return cleaned;
}

export function normalizePhoneNumber(phone: string): string {
  // Return empty/falsy values as-is
  if (!phone) return phone;

  // Strip non-digit characters
  const digits = phone.replace(/\D/g, "");

  // US 10-digit number → add +1 prefix
  if (digits.length === 10) {
    return `+1${digits}`;
  }

  // US 11-digit with country code → add + prefix (no double prefix)
  if (digits.length === 11 && digits[0] === "1") {
    return `+${digits}`;
  }

  // Otherwise return raw value (non-US or non-normalizable - best effort)
  return phone;
}
