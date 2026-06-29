import { Sparkles } from "lucide-react";

export default function ComingSoonLayout() {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 text-center h-screen overflow-hidden">
      <Sparkles className="size-12 text-muted-foreground" />
      <h1 className="text-2xl font-semibold">Coming Soon</h1>
      <p className="text-muted-foreground max-w-md">
        Something Big is Brewing. Check back soon!
      </p>
    </div>
  );
}
