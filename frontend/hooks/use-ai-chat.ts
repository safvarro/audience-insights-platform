"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { Message, StreamingState } from "@/types/ai-chat";
import { fetchChatSession } from "@/lib/api";
import { useStreamingMessage } from "./use-streaming-message";

interface UseAIChatOptions {
  sessionId: string | null;
  isNewSession?: boolean;
  onFirstMessage?: () => void;
}

export function useAIChat({ sessionId, isNewSession, onFirstMessage }: UseAIChatOptions) {
  const queryClient = useQueryClient();
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  // Non-null while a stream is active; its value is the user message that triggered it
  const [streamingMessage, setStreamingMessage] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const isNewSessionRef = useRef(false);

  // Fetch history whenever sessionId changes
  useEffect(() => {
    if (!sessionId) {
      setMessages([]);
      setStreamingMessage(null);
      setIsLoadingHistory(false);
      isNewSessionRef.current = false;
      return;
    }

    if (isNewSession) {
      setMessages([]);
      setStreamingMessage(null);
      isNewSessionRef.current = true;
      setIsLoadingHistory(false);
      return;
    }

    setIsLoadingHistory(true);
    setMessages([]);
    setStreamingMessage(null);

    fetchChatSession(sessionId)
      .then((session) => {
        const msgs = session.messages.map((msg) => ({
          role: msg.role as "user" | "assistant",
          content: msg.content,
        }));
        setMessages(msgs);
        isNewSessionRef.current = msgs.length === 0;
      })
      .catch(() => {
        setMessages([]);
        isNewSessionRef.current = true;
      })
      .finally(() => setIsLoadingHistory(false));
  }, [sessionId, isNewSession]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingMessage]);

  const handleDone = useCallback(
    (content: string, _doneSessionId: string) => {
      setMessages((prev) => [...prev, { role: "assistant", content }]);
      setStreamingMessage(null);
      queryClient.invalidateQueries({ queryKey: ["categories"] });
      queryClient.invalidateQueries({ queryKey: ["category-metadata"] });
      if (isNewSessionRef.current) {
        isNewSessionRef.current = false;
        onFirstMessage?.();
      }
    },
    [queryClient, onFirstMessage],
  );

  const handleStreamError = useCallback((errMsg: string) => {
    setMessages((prev) => [
      ...prev,
      { role: "assistant", content: `Sorry, something went wrong: ${errMsg}` },
    ]);
    setStreamingMessage(null);
  }, []);

  const streamingState = useStreamingMessage({
    sessionId,
    message: streamingMessage,
    onDone: handleDone,
    onError: handleStreamError,
  });

  const handleSend = useCallback(
    (text?: string) => {
      if (!sessionId) return;
      const messageText = text ?? inputValue.trim();
      if (!messageText || streamingMessage !== null) return;

      setMessages((prev) => [...prev, { role: "user", content: messageText }]);
      setInputValue("");
      setStreamingMessage(messageText);
    },
    [inputValue, streamingMessage, sessionId],
  );

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        handleSend();
      }
    },
    [handleSend],
  );

  // Only expose streamingState when a stream is actually active
  const activeStreamingState: StreamingState | null =
    streamingMessage !== null ? streamingState : null;

  return {
    messages,
    inputValue,
    setInputValue,
    isLoadingHistory,
    activeStreamingState,
    messagesEndRef,
    handleSend,
    handleKeyDown,
  };
}
