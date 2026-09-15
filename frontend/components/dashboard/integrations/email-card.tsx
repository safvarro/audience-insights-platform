"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { IntegrationCard } from "./integration-card";
import { INTEGRATIONS } from "./integrations.config";

const config = INTEGRATIONS.email;

const LS_CONNECTED_KEY = "email-integration-connected";
const LS_AUTO_ANALYZE_KEY = "email-integration-auto-analyze";

function readLS(key: string, fallback: boolean): boolean {
  if (typeof window === "undefined") return fallback;
  const val = localStorage.getItem(key);
  if (val === null) return fallback;
  return val === "true";
}

export function EmailCard() {
  const [connected, setConnected] = useState(() => readLS(LS_CONNECTED_KEY, false));
  const [autoAnalyze, setAutoAnalyze] = useState(() => readLS(LS_AUTO_ANALYZE_KEY, true));
  const [connecting, setConnecting] = useState(false);

  const handleConnect = () => {
    setConnecting(true);
    setTimeout(() => {
      setConnected(true);
      setConnecting(false);
      localStorage.setItem(LS_CONNECTED_KEY, "true");
    }, 1500);
  };

  const handleDisconnect = () => {
    setConnected(false);
    localStorage.removeItem(LS_CONNECTED_KEY);
    localStorage.removeItem(LS_AUTO_ANALYZE_KEY);
  };

  const handleAutoAnalyzeChange = (checked: boolean) => {
    setAutoAnalyze(checked);
    localStorage.setItem(LS_AUTO_ANALYZE_KEY, String(checked));
  };

  if (connecting) {
    return <IntegrationCard config={config} status="loading" />;
  }

  if (connected) {
    return (
      <IntegrationCard
        config={config}
        status="connected"
        footerContent={
          <Button
            variant="ghost"
            size="sm"
            className="w-full"
            onClick={handleDisconnect}
          >
            Disconnect
          </Button>
        }
      >
        <div className="flex items-center justify-between gap-4 w-full text-left">
          <div className="space-y-0.5">
            <p className="text-sm font-medium">Auto-analyze new emails</p>
            <p className="text-xs text-muted-foreground">
              Automatically generate insights from incoming messages
            </p>
          </div>
          <Switch
            checked={autoAnalyze}
            onCheckedChange={handleAutoAnalyzeChange}
          />
        </div>

      </IntegrationCard>
    );
  }

  return (
    <IntegrationCard
      config={config}
      status="disconnected"
      footerContent={
        <Button
          variant="outline"
          size="sm"
          className="w-full"
          onClick={handleConnect}
        >
          Connect Email
        </Button>
      }
    />
  );
}
