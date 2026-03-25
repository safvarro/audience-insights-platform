import { Sparkles, BarChart3, Users, TrendingUp, Target } from "lucide-react";
import { SuggestedPrompt } from "@/types/ai-chat";

const iconMap = {
  BarChart3,
  Users,
  TrendingUp,
  Target,
} as const;

interface ChatEmptyStateProps {
  prompts: SuggestedPrompt[];
  onSelectPrompt: (prompt: string) => void;
}

export function ChatEmptyState({ prompts, onSelectPrompt }: ChatEmptyStateProps) {
  return (
    <div className="flex-1 flex flex-col items-center justify-center px-4">
      <div className="w-12 h-12 rounded-full bg-[#001622] flex items-center justify-center mb-5">
        <Sparkles className="w-6 h-6 text-white" />
      </div>
      <h2 className="text-xl font-semibold mb-8">How can I help you today?</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-xl">
        {prompts.map((item) => {
          const Icon = iconMap[item.icon as keyof typeof iconMap];
          return (
            <button
              key={item.title}
              onClick={() => onSelectPrompt(item.prompt)}
              className="border rounded-xl p-4 text-left hover:bg-muted/50 transition-colors group"
            >
              <div className="flex items-start gap-3">
                {Icon && (
                  <Icon className="w-4 h-4 mt-0.5 text-muted-foreground group-hover:text-foreground transition-colors" />
                )}
                <div>
                  <p className="text-sm font-medium">{item.title}</p>
                  <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
                    {item.prompt}
                  </p>
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
