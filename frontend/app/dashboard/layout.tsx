"use client";

import AppSidebar from "@/components/dashboard/app-sidebar";
import { SidebarProvider } from "@/components/ui/sidebar";
import { PushNotificationProvider } from "@/components/providers/push-notification-context";
import { PushNotificationOverlay } from "@/components/dashboard/push-notification-overlay";
import { SalesforceFieldWatcher } from "@/components/dashboard/integrations/salesforce-field-watcher";
import { OnboardingProvider } from "@/components/providers/onboarding-provider";
import React from "react";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <SidebarProvider>
      <AppSidebar />
      <SalesforceFieldWatcher />
      <PushNotificationProvider>
        <OnboardingProvider>
          <main className="w-full min-h-screen bg-[#F6F5FF] bg-fixed bg-linear-to-br from-[#81188C]/5 to-[#49D390]/5">
            <div className="max-w-[1800px] mx-auto w-full min-h-screen">
              {children}
            </div>
          </main>
        </OnboardingProvider>
        <PushNotificationOverlay />
      </PushNotificationProvider>
    </SidebarProvider>
  );
}
