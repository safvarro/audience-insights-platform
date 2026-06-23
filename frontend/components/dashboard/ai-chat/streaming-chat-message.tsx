"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Loader2, Sparkles } from "lucide-react";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { MarkdownContent } from "@/components/ui/markdown-content";
import type { StreamingState } from "@/types/ai-chat";
import { formatTtft } from "@/hooks/use-streaming-message";

interface StreamingChatMessageProps {
  state: StreamingState;
}

export function StreamingChatMessage({ state }: StreamingChatMessageProps) {
  const { content, thinking, isStreaming, ttft_ms } = state;
  const hasThinking = thinking.length > 0;

  // Accordion is open while thinking and no text yet; collapses once text arrives or stream ends
  const [isOpen, setIsOpen] = useState(false);
  useEffect(() => {
    if (hasThinking && isStreaming && content === "") {
      setIsOpen(true);
    } else {
      setIsOpen(false);
    }
  }, [hasThinking, isStreaming, content]);

  const showDots = !hasThinking && content === "" && isStreaming;
  const thoughtDuration = ttft_ms !== null ? formatTtft(ttft_ms) : null;

  return (
    <div className="flex gap-3 max-w-3xl mx-auto">
      <div className="flex-shrink-0 w-7 h-7 rounded-full bg-[#001622] flex items-center justify-center">
        <Sparkles className="w-3.5 h-3.5 text-white" />
      </div>

      <div className="pt-0.5 flex-1 min-w-0">
        {/* Thinking accordion — only rendered when there are tool events */}
        {hasThinking && (
          <Collapsible open={isOpen} onOpenChange={setIsOpen} className="mb-3">
            <CollapsibleTrigger className="flex items-center gap-2 text-xs text-muted-foreground hover:text-foreground transition-colors">
              {isStreaming && content === "" ? (
                <Loader2 className="w-3 h-3 animate-spin" />
              ) : (
                <CheckCircle2 className="w-3 h-3 text-green-600" />
              )}
              <span>
                {isStreaming && content === ""
                  ? "Thinking\u2026"
                  : thoughtDuration
                  ? `Thought for ${thoughtDuration}`
                  : "Thought"}
              </span>
            </CollapsibleTrigger>
            <CollapsibleContent>
              <ul className="mt-2 space-y-1.5 pl-1">
                {thinking.map((t, i) => (
                  <li key={`${t.tool}-${i}`} className="flex items-center gap-2 text-xs text-muted-foreground">
                    {t.status === "running" ? (
                      <Loader2 className="w-3 h-3 animate-spin flex-shrink-0" />
                    ) : (
                      <CheckCircle2 className="w-3 h-3 text-green-600 flex-shrink-0" />
                    )}
                    <span>{t.label}</span>
                  </li>
                ))}
              </ul>
            </CollapsibleContent>
          </Collapsible>
        )}

        {/* Bouncing dots — shown only before first token and when no thinking accordion */}
        {showDots && (
          <div className="flex gap-1.5 items-center h-5 pt-1">
            <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
            <span
              className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
              style={{ animationDelay: "0.15s" }}
            />
            <span
              className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
              style={{ animationDelay: "0.3s" }}
            />
          </div>
        )}

        {/* Streaming text — rendered once first token arrives */}
        {content !== "" && (
          <>
            <MarkdownContent content={content} className="text-sm" />
            {isStreaming && (
              <span
                className="inline-block w-px h-4 bg-foreground animate-pulse"
                aria-hidden="true"
              />
            )}
          </>
        )}

        {/* TTFT footer — shown once stream completes */}
        {!isStreaming && ttft_ms !== null && !hasThinking && (
          <p className="text-xs text-muted-foreground mt-1.5">{formatTtft(ttft_ms)}</p>
        )}
      </div>
    </div>
  );
}
