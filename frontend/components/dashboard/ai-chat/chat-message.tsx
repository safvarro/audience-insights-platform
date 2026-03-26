import { Sparkles } from "lucide-react";
import { Message } from "@/types/ai-chat";
import { MarkdownContent } from "@/components/ui/markdown-content";

interface ChatMessageProps {
  message: Message;
}

export function ChatMessage({ message }: ChatMessageProps) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end max-w-3xl mx-auto">
        <div className="bg-muted rounded-2xl px-4 py-2.5 max-w-[75%]">
          <p className="text-sm leading-relaxed whitespace-pre-line">
            {message.content}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex gap-3 max-w-3xl mx-auto">
      <div className="flex-shrink-0 w-7 h-7 rounded-full bg-[#001622] flex items-center justify-center">
        <Sparkles className="w-3.5 h-3.5 text-white" />
      </div>
      <div className="pt-0.5 max-w-[85%]">
        <MarkdownContent content={message.content} className="text-sm" />
      </div>
    </div>
  );
}
