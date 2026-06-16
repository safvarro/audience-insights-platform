"use client";

import { useEffect } from "react";
import type { Message, StreamingState } from "@/types/ai-chat";
import { ChatMessage } from "./chat-message";
import { StreamingChatMessage } from "./streaming-chat-message";

interface ChatMessageListProps {
  messages: Message[];
  activeStreamingState: StreamingState | null;
  messagesEndRef: React.RefObject<HTMLDivElement | null>;
}

export function ChatMessageList({
  messages,
  activeStreamingState,
  messagesEndRef,
}: ChatMessageListProps) {
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeStreamingState, messagesEndRef]);

  return (
    <div className="flex-1 overflow-y-auto py-6">
      <div className="max-w-3xl mx-auto space-y-6">
        {messages.map((message, index) => (
          <ChatMessage key={index} message={message} />
        ))}
        {activeStreamingState && (
          <StreamingChatMessage state={activeStreamingState} />
        )}
        <div ref={messagesEndRef} />
      </div>
    </div>
  );
}
