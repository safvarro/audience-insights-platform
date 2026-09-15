"use client";

import React, { createContext, useContext, useState } from "react";
import type { SalesforcePushResponse } from "@/types/salesforce";

type NotificationState = {
  result: SalesforcePushResponse;
  trigger: "Auto-push" | "Manual push";
  timestamp: Date;
} | null;

type PushNotificationContextValue = {
  notification: NotificationState;
  showNotification: (
    result: SalesforcePushResponse,
    trigger: "Auto-push" | "Manual push"
  ) => void;
  dismissNotification: () => void;
  isLoading: boolean;
  setLoading: (loading: boolean) => void;
};

const PushNotificationContext =
  createContext<PushNotificationContextValue | null>(null);

export function usePushNotification() {
  const context = useContext(PushNotificationContext);
  if (!context) {
    throw new Error(
      "usePushNotification must be used within PushNotificationProvider"
    );
  }
  return context;
}

export function PushNotificationProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [notification, setNotification] = useState<NotificationState>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);

  const showNotification = (
    result: SalesforcePushResponse,
    trigger: "Auto-push" | "Manual push"
  ) => {
    setNotification({
      result,
      trigger,
      timestamp: new Date(),
    });
  };

  const dismissNotification = () => {
    setNotification(null);
  };

  const setLoading = (loading: boolean) => {
    setIsLoading(loading);
  };

  const value: PushNotificationContextValue = {
    notification,
    showNotification,
    dismissNotification,
    isLoading,
    setLoading,
  };

  return (
    <PushNotificationContext.Provider value={value}>
      {children}
    </PushNotificationContext.Provider>
  );
}
