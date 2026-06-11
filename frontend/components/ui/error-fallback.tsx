"use client";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { AlertCircle, type LucideIcon } from "lucide-react";

interface ErrorFallbackAction {
  label: string;
  onClick?: () => void;
  href?: string;
  variant?: "default" | "outline" | "secondary" | "ghost" | "destructive";
}

interface ErrorFallbackProps {
  title: string;
  description: string;
  supportMessage?: string;
  icon?: LucideIcon;
  actions?: ErrorFallbackAction[];
  className?: string;
}

export function ErrorFallback({
  title,
  description,
  supportMessage = "If this problem persists, please contact support.",
  icon: Icon = AlertCircle,
  actions = [],
  className,
}: ErrorFallbackProps) {
  return (
    <div
      className={cn(
        "flex min-h-screen flex-col items-center justify-center bg-background p-4",
        className,
      )}
    >
      <Card className="w-full max-w-md">
        <CardContent className="space-y-6 pt-6">
          <div className="flex flex-col items-center space-y-4 text-center">
            <div className="flex size-12 items-center justify-center rounded-full bg-destructive/10">
              <Icon className="size-6 text-destructive" />
            </div>
            <div className="space-y-2">
              <h1 className="text-2xl font-bold text-foreground">{title}</h1>
              <p className="text-muted-foreground">{description}</p>
            </div>
          </div>

          {supportMessage && (
            <div className="rounded-md bg-muted p-4">
              <p className="text-center text-sm text-muted-foreground">
                {supportMessage}
              </p>
            </div>
          )}

          {actions.length > 0 && (
            <div className="flex flex-col gap-2 sm:flex-row sm:justify-center">
              {actions.map((action) =>
                action.href ? (
                  <a key={action.label} href={action.href}>
                    <Button variant={action.variant ?? "outline"} className="w-full">
                      {action.label}
                    </Button>
                  </a>
                ) : (
                  <Button
                    key={action.label}
                    variant={action.variant ?? "outline"}
                    onClick={action.onClick}
                  >
                    {action.label}
                  </Button>
                ),
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
