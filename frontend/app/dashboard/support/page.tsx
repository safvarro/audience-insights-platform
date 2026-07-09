"use client";

// import { useState } from "react";
import { Card, CardContent } from "@/components/ui/card";
// import {
//   Collapsible,
//   CollapsibleTrigger,
//   CollapsibleContent,
// } from "@/components/ui/collapsible";
import { AlertCircle, Mail } from "lucide-react";
// import { ChevronDown } from "lucide-react";

const quickLinks = [
  {
    title: "Email Support",
    description: "Get in touch with our team",
    icon: Mail,
    href: "#",
  },
  {
    title: "Report an Issue",
    description: "Let us know about any problems",
    icon: AlertCircle,
    href: "#",
  },
];

// const faqs = [
//   {
//     question: "What is the Audiences section?",
//     answer:
//       "The Audiences section lets you create, manage, and explore your target audience segments. You can define custom audiences based on firmographic and behavioral criteria to focus your outreach.",
//   },
//   {
//     question: "What can I see in the Audience Insights page?",
//     answer:
//       "The Audience Insights page provides detailed analytics about your audience segments, including demographics, industry breakdowns, engagement metrics, and behavioral trends.",
//   },
//   {
//     question: "How does Lead Scoring work?",
//     answer:
//       "Lead Scoring ranks your leads based on how well they match your Ideal Customer Profile (ICP). Each lead receives a score reflecting fit and engagement, helping you prioritize outreach.",
//   },
//   {
//     question: "Can I export my leads?",
//     answer:
//       "Yes, you can export your scored leads directly from the Lead Scoring page. Use the export button to download your leads as a CSV file for use in external tools.",
//   },
//   {
//     question: "What are Sales Insights?",
//     answer:
//       "Sales Insights will provide analytics on your sales pipeline, conversion rates, and revenue trends. This feature is coming soon.",
//   },
//   {
//     question: "What is AI Chat?",
//     answer:
//       "AI Chat will let you ask natural-language questions about your data and receive instant, AI-powered answers. This feature is coming soon.",
//   },
//   {
//     question: "What are Integrations?",
//     answer:
//       "Integrations will allow you to connect third-party tools such as your CRM, marketing platforms, and data providers to enrich your workflows. This feature is coming soon.",
//   },
//   {
//     question: "Where can I manage my subscription and billing?",
//     answer:
//       "The Billing section will let you view your current plan, update payment methods, and manage your subscription. This feature is coming soon.",
//   },
//   {
//     question: "How can I contact support?",
//     answer:
//       "You can reach our support team by email or by using the quick links at the top of this page to send a message or report an issue.",
//   },
// ];

const SupportPage = () => {
  // const [openItems, setOpenItems] = useState<number[]>([]);

  // const toggleItem = (index: number) => {
  //   setOpenItems((prev) =>
  //     prev.includes(index) ? prev.filter((i) => i !== index) : [...prev, index]
  //   );
  // };

  return (
    <div className="mx-40 my-5 space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-semibold">Support</h1>
        <p className="text-muted-foreground mt-1">
          Get help and find answers to your questions
        </p>
      </div>

      {/* Quick Links */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {quickLinks.map((link) => (
          <a key={link.title} href={link.href} target="_blank" rel="noopener noreferrer">
            <Card className="hover:shadow-md transition-shadow cursor-pointer h-full">
              <CardContent className="flex items-start gap-4 pt-2">
                <div className="p-2 rounded-md bg-primary/10">
                  <link.icon className="h-5 w-5 text-primary" />
                </div>
                <div>
                  <h3 className="font-medium">{link.title}</h3>
                  <p className="text-sm text-muted-foreground">
                    {link.description}
                  </p>
                </div>
              </CardContent>
            </Card>
          </a>
        ))}
      </div>

      {/* FAQ Section - temporarily disabled
      <div>
        <h2 className="text-lg font-semibold mb-4">Frequently Asked Questions</h2>
        <Card>
          <CardContent className="divide-y">
            {faqs.map((faq, index) => (
              <Collapsible
                key={index}
                open={openItems.includes(index)}
                onOpenChange={() => toggleItem(index)}
              >
                <CollapsibleTrigger className="flex items-center justify-between w-full py-4 px-2 text-left hover:bg-muted hover:text-primary cursor-pointer rounded-md transition-colors">
                  <span className="font-medium">{faq.question}</span>
                  <ChevronDown
                    className={`h-4 w-4 text-muted-foreground transition-transform ${
                      openItems.includes(index) ? "rotate-180" : ""
                    }`}
                  />
                </CollapsibleTrigger>
                <CollapsibleContent className="pb-4 px-2 text-muted-foreground text-sm">
                  {faq.answer}
                </CollapsibleContent>
              </Collapsible>
            ))}
          </CardContent>
        </Card>
      </div>
      */}
    </div>
  );
};

export default SupportPage;
