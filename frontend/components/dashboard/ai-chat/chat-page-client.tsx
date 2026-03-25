"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAIChat } from "@/hooks/use-ai-chat";
import { CHAT_SESSIONS_REFRESH_EVENT } from "@/hooks/use-chat-sessions";
import { AI_SUGGESTED_PROMPTS } from "@/constants/ai-chat";
import { fetchChatSessions } from "@/lib/api";
import { ChatHeader } from "./chat-header";
import { ChatEmptyState } from "./chat-empty-state";
import { ChatMessageList } from "./chat-message-list";
import { ChatInput } from "./chat-input";
import { ChatHistoryLoading } from "./chat-history-loading";
import { OnboardingChat } from "./onboarding-chat";

type ChatMode = "loading" | "onboarding" | "normal";

export function ChatPageClient() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const activeSessionId = searchParams.get("session");

  const [mode, setMode] = useState<ChatMode>("loading");
  const [pendingMessage, setPendingMessage] = useState<string | null>(null);
  const newSessionRef = useRef<string | null>(null);
  const isNewSession = activeSessionId != null && activeSessionId === newSessionRef.current;

  useEffect(() => {
    if (activeSessionId) {
      setMode("normal");
      return;
    }

    if (localStorage.getItem("onboarding_chat_done")) {
      setMode("normal");
      return;
    }

    fetchChatSessions()
      .then((data) => {
        setMode(data.total === 0 ? "onboarding" : "normal");
      })
      .catch(() => {
        setMode("normal");
      });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const handleOnboardingComplete = useCallback(() => {
    window.dispatchEvent(new Event(CHAT_SESSIONS_REFRESH_EVENT));
  }, []);

  const handleFirstMessage = useCallback(() => {
    window.dispatchEvent(new Event(CHAT_SESSIONS_REFRESH_EVENT));
  }, []);

  const {
    messages,
    inputValue,
    setInputValue,
    isLoadingHistory,
    activeStreamingState,
    messagesEndRef,
    handleSend,
  } = useAIChat({ sessionId: activeSessionId, isNewSession, onFirstMessage: handleFirstMessage });

  useEffect(() => {
    if (activeSessionId && pendingMessage) {
      handleSend(pendingMessage);
      setPendingMessage(null);
    }
  }, [activeSessionId, pendingMessage, handleSend]);

  const handleSendOrCreate = useCallback(
    (text?: string) => {
      const messageText = text ?? inputValue.trim();
      if (!messageText) return;

      if (!activeSessionId) {
        setPendingMessage(messageText);
        const sessionId = crypto.randomUUID();
        newSessionRef.current = sessionId;
        router.push(`/dashboard/ai-chat?session=${sessionId}`);
        return;
      }

      handleSend(messageText);
    },
    [activeSessionId, handleSend, inputValue, router],
  );

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleSendOrCreate();
      }
    },
    [handleSendOrCreate],
  );

  if (mode === "loading") {
    return (
      <div className="h-screen flex flex-col bg-white/80 rounded-lg overflow-hidden">
        <ChatHeader />
        <ChatHistoryLoading />
      </div>
    );
  }

  if (mode === "onboarding") {
    return <OnboardingChat onComplete={handleOnboardingComplete} />;
  }

  const hasMessages = messages.length > 0 || activeStreamingState !== null;

  return (
    <div className="h-screen flex flex-col bg-white/80 rounded-lg overflow-hidden">
      <ChatHeader />

      {isLoadingHistory ? (
        <ChatHistoryLoading />
      ) : hasMessages ? (
        <ChatMessageList
          messages={messages}
          activeStreamingState={activeStreamingState}
          messagesEndRef={messagesEndRef}
        />
      ) : (
        <ChatEmptyState
          prompts={AI_SUGGESTED_PROMPTS}
          onSelectPrompt={handleSendOrCreate}
        />
      )}

      <ChatInput
        value={inputValue}
        onChange={setInputValue}
        onSend={() => handleSendOrCreate()}
        onKeyDown={handleKeyDown}
      />
    </div>
  );
}
