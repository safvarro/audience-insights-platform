"use client";

import { useCallback } from "react";
import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useOnboardingChat } from "@/hooks/use-onboarding-chat";
import { ChatHeader } from "./chat-header";
import { ChatMessageList } from "./chat-message-list";
import { ChatInput } from "./chat-input";

interface OnboardingChatProps {
  onComplete: () => void;
}

export function OnboardingChat({ onComplete }: OnboardingChatProps) {
  const {
    messages,
    inputValue,
    setInputValue,
    isTyping,
    status,
    messagesEndRef,
    handleSend,
    handleKeyDown,
  } = useOnboardingChat({ onComplete });

  const handleSendFromInput = useCallback(() => {
    handleSend();
  }, [handleSend]);

  return (
    <div className="h-screen flex flex-col bg-white/80 rounded-lg overflow-hidden">
      <ChatHeader />

      <ChatMessageList
        messages={messages}
        activeStreamingState={isTyping ? { content: "", thinking: [], isStreaming: true, ttft_ms: null } : null}
        messagesEndRef={messagesEndRef}
      />

      {status === "completed" ? (
        <div className="max-w-3xl mx-auto w-full px-4 pb-4">
          <Link
            href="/dashboard/audiences"
            className="flex items-center justify-center gap-2 w-full rounded-2xl border bg-primary text-primary-foreground shadow-sm px-4 py-3 text-sm font-medium hover:bg-primary/90 transition-colors"
          >
            Ver suas personas
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      ) : (
        <ChatInput
          value={inputValue}
          onChange={setInputValue}
          onSend={handleSendFromInput}
          onKeyDown={handleKeyDown}
        />
      )}
    </div>
  );
}
