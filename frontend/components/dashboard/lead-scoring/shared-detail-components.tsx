"use client";

import { CopyButton } from "@/components/ui/copy-button";
import { useCopyToClipboard } from "@/hooks/use-copy-to-clipboard";
import {
  cleanPhoneNumber,
  cn,
  formatPhoneNumber,
  resolveProspectContacts,
} from "@/lib/utils";
import { buildNameSyncKey, useSalesforceSyncMap } from "@/hooks/use-salesforce";
import type { ProspectData } from "@/types/api";
import type { LucideIcon } from "lucide-react";
import {
  Building2,
  Mail,
  Phone,
} from "lucide-react";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faSalesforce } from "@fortawesome/free-brands-svg-icons";

export function ContactRow({
  icon: Icon,
  label,
  displayValue,
  copyValue,
}: {
  icon: LucideIcon;
  label?: string;
  displayValue: string;
  copyValue: string;
}) {
  const { copied, copy } = useCopyToClipboard();

  return (
    <div
      className="group flex items-center gap-2 text-sm cursor-pointer rounded-md px-1 -mx-1 py-0.5 hover:bg-gray-50 transition-colors"
      onClick={() => copy(copyValue)}
    >
      <Icon className="h-4 w-4 text-muted-foreground group-hover:text-indigo-600 flex-shrink-0 transition-colors" />
      <span className="text-foreground group-hover:text-indigo-600 truncate transition-colors">
        {label && <span className="text-muted-foreground">{label} </span>}
        {displayValue}
      </span>
      <CopyButton value={copyValue} copied={copied} />
    </div>
  );
}

export function getScoreExplanation(
  score: number,
  category: string,
): { factors: string[]; summary: string } {
  const factors: string[] = [];
  let summary = "";

  if (score >= 88) {
    factors.push("High alignment with ideal customer profile");
    factors.push("Strong demographic and firmographic match");
    factors.push("Behavioral signals indicate purchase readiness");
    summary =
      "This prospect shows exceptional alignment with your target audience. Prioritize immediate outreach.";
  } else if (score >= 85) {
    factors.push("Good alignment with target customer attributes");
    factors.push("Demographic profile matches key segments");
    factors.push("Some positive engagement indicators present");
    summary =
      "This prospect has strong potential. Consider personalized outreach within your standard timeline.";
  } else {
    factors.push("Partial match with ideal customer profile");
    factors.push("Some attributes align with target segments");
    factors.push("May require nurturing before conversion");
    summary =
      "This prospect shows moderate fit. Consider adding to nurture campaigns for long-term engagement.";
  }

  if (category === "Suite Lease") {
    factors.push("Profile indicates capacity for premium commitment");
  } else if (category === "Suite Rental") {
    factors.push("Shows interest in flexible premium experiences");
  } else if (category === "Season Ticket") {
    factors.push("Demonstrates loyalty and recurring engagement patterns");
  } else if (category === "Corporate Sponsor") {
    factors.push("Business profile suggests sponsorship potential");
  }

  return { factors, summary };
}


export function ContactActions({
  prospect,
  isSalesforceConnected,
  onPushToSalesforce,
}: {
  prospect: ProspectData;
  isSalesforceConnected?: boolean;
  onPushToSalesforce?: () => void;
}) {
  const { emails, phones } = resolveProspectContacts(prospect);
  const salesforceSyncMap = useSalesforceSyncMap();
  const firstEmail = emails[0];
  const firstPhone = phones[0];

  const nameKey = buildNameSyncKey(prospect.last_name, prospect.first_name, prospect.company_name);
  const isAlreadyPushed = !!(
    salesforceSyncMap &&
    ((firstEmail && salesforceSyncMap.has(firstEmail.toLowerCase())) ||
      salesforceSyncMap.has(nameKey))
  );

  return (
    <div className="flex items-center gap-4">
      {firstEmail && (
        <a
          href={`mailto:${firstEmail}`}
          className="flex flex-col items-center gap-1.5"
        >
          <div className="w-12 h-12 rounded-full border bg-gray-50 hover:bg-gray-100 flex items-center justify-center transition-colors">
            <Mail className="h-5 w-5 text-gray-600" />
          </div>
          <span className="text-xs text-muted-foreground">Email</span>
        </a>
      )}
      {firstPhone && (
        <a
          href={`tel:${cleanPhoneNumber(firstPhone)}`}
          className="flex flex-col items-center gap-1.5"
        >
          <div className="w-12 h-12 rounded-full border bg-gray-50 hover:bg-gray-100 flex items-center justify-center transition-colors">
            <Phone className="h-5 w-5 text-gray-600" />
          </div>
          <span className="text-xs text-muted-foreground">Phone</span>
        </a>
      )}
      {isSalesforceConnected && (
        <button
          onClick={isAlreadyPushed ? undefined : onPushToSalesforce}
          disabled={isAlreadyPushed}
          className="flex flex-col items-center gap-1.5"
        >
          <div className={cn(
            "w-12 h-12 rounded-full border flex items-center justify-center transition-colors",
            isAlreadyPushed
              ? "bg-gray-50 cursor-default opacity-50"
              : "bg-gray-50 hover:bg-[#1798c1]/10 cursor-pointer",
          )}>
            <FontAwesomeIcon
              icon={faSalesforce}
              className="text-lg text-[#1798c1]"
            />
          </div>
          <span className="text-xs text-muted-foreground">
            {isAlreadyPushed ? "In Salesforce" : "Salesforce"}
          </span>
        </button>
      )}
    </div>
  );
}

export function ContactDetails({ prospect }: { prospect: ProspectData }) {
  const { emails, phones } = resolveProspectContacts(prospect);

  return (
    <div className="space-y-2">
      <p className="text-sm text-muted-foreground">Contact Details</p>
      <div className="space-y-1.5">
        {prospect.company_name && (
          <ContactRow
            icon={Building2}
            displayValue={prospect.company_name}
            copyValue={prospect.company_name}
          />
        )}
        {emails.map((email, i) => (
          <ContactRow
            key={`email-${i}`}
            icon={Mail}
            label={emails.length > 1 ? `Email ${i + 1}:` : undefined}
            displayValue={email}
            copyValue={email}
          />
        ))}
        {phones.map((phone, i) => (
          <ContactRow
            key={`phone-${i}`}
            icon={Phone}
            label={phones.length > 1 ? `Phone ${i + 1}:` : undefined}
            displayValue={formatPhoneNumber(phone)}
            copyValue={cleanPhoneNumber(phone)}
          />
        ))}
      </div>
    </div>
  );
}
