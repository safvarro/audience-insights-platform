import { Lock, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

interface FeatureLockedProps {
  featureName: string;
  title?: string;
  description?: string;
  icon?: LucideIcon;
  className?: string;
}

export function FeatureLocked({
  featureName,
  title = "Feature Locked",
  description,
  icon: Icon = Lock,
  className,
}: FeatureLockedProps) {
  return (
    <div
      className={cn(
        "flex flex-1 flex-col items-center justify-center gap-4 text-center h-screen overflow-hidden",
        className,
      )}
    >
      <Icon className="size-12 text-muted-foreground" />
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="text-muted-foreground max-w-md">
        {description ??
          `You don't have access to ${featureName}. Contact your administrator.`}
      </p>
    </div>
  );
}
