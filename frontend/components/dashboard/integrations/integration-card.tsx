import type { ReactNode } from "react";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import type { IntegrationCardConfig } from "./integrations.config";

type IntegrationStatus = "connected" | "disconnected" | "loading" | "coming-soon";

export interface IntegrationCardProps {
  config: IntegrationCardConfig;
  status: IntegrationStatus;
  children?: ReactNode;
  footerContent?: ReactNode;
}

function StatusBadge({ status }: { status: IntegrationStatus }) {
  switch (status) {
    case "connected":
      return (
        <Badge variant="outline" className="gap-1.5 font-medium">
          <div className="w-1.5 h-1.5 rounded-full bg-green-500" />
          Connected
        </Badge>
      );
    case "disconnected":
      return (
        <Badge variant="outline" className="gap-1.5 font-medium text-muted-foreground">
          <div className="w-1.5 h-1.5 rounded-full bg-gray-400" />
          Not connected
        </Badge>
      );
    case "loading":
      return (
        <Badge variant="outline" className="gap-1.5 font-medium text-muted-foreground">
          <Loader2 className="h-3 w-3 animate-spin" />
          Checking...
        </Badge>
      );
    case "coming-soon":
      return (
        <Badge variant="secondary" className="font-medium">
          Coming Soon
        </Badge>
      );
  }
}

export function IntegrationCard({
  config,
  status,
  children,
  footerContent,
}: IntegrationCardProps) {
  const isComingSoon = status === "coming-soon";

  return (
    <Card
      className={cn(
        "rounded-xl shadow-none overflow-hidden border-t-[3px] hover:border-muted-foreground/30 transition-colors",
        isComingSoon && "opacity-60"
      )}
      style={{ borderTopColor: config.brandColor }}
    >
      <CardContent className="pt-5 flex flex-col gap-4">
        {/* Header: icon + title inline */}
        <div className="flex items-center gap-3">
          <div
            className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0"
            style={{ backgroundColor: `${config.brandColor}12` }}
          >
            <FontAwesomeIcon
              icon={config.icon}
              className="text-lg"
              style={{ color: config.brandColor }}
            />
          </div>
          <div className="min-w-0">
            <h3 className="text-sm font-semibold">{config.name}</h3>
            <p className="text-xs text-muted-foreground">{config.subtitle}</p>
          </div>
          <div className="ml-auto">
            <StatusBadge status={status} />
          </div>
        </div>

        {/* Description */}
        <p className="text-sm text-muted-foreground leading-relaxed">
          {config.description}
        </p>

        {/* Extra content */}
        {children}
      </CardContent>

      {footerContent && (
        <CardFooter>{footerContent}</CardFooter>
      )}
    </Card>
  );
}
