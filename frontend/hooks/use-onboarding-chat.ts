"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { Message } from "@/types/ai-chat";
import { sendOnboardingMessage } from "@/lib/api";

interface UseOnboardingChatOptions {
  onComplete: () => void;
}

export function useOnboardingChat({ onComplete }: UseOnboardingChatOptions) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [status, setStatus] = useState<"onboarding" | "completed">("onboarding");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const sessionIdRef = useRef(crypto.randomUUID());
  const hasStartedRef = useRef(false);

  // Auto-send "start" on mount to get the greeting
  useEffect(() => {
    if (hasStartedRef.current) return;
    hasStartedRef.current = true;

    setIsTyping(true);
    sendOnboardingMessage({
      session_id: sessionIdRef.current,
      message: "start",
    })
      .then((response) => {
        setMessages([{ role: "assistant", content: response.reply }]);
        setStatus(response.status);
      })
      .catch(() => {
        setMessages([
          {
            role: "assistant",
            content: "Sorry, I couldn't start the onboarding. Please refresh the page and try again.",
          },
        ]);
      })
      .finally(() => setIsTyping(false));
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = useCallback(
    async (text?: string) => {
      const messageText = text || inputValue.trim();
      if (!messageText || isTyping) return;

      const userMessage: Message = { role: "user", content: messageText };
      setMessages((prev) => [...prev, userMessage]);
      setInputValue("");
      setIsTyping(true);

      try {
        const response = await sendOnboardingMessage({
          session_id: sessionIdRef.current,
          message: messageText,
        });

        setMessages((prev) => [
          ...prev,
          { role: "assistant", content: response.reply },
        ]);
        setStatus(response.status);

        if (response.status === "completed") {
          localStorage.setItem("onboarding_chat_done", "true");
          onComplete();
        }
      } catch {
        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            content: "Something went wrong. Please try sending your message again.",
          },
        ]);
      } finally {
        setIsTyping(false);
      }
    },
    [inputValue, isTyping, onComplete],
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

  return {
    messages,
    inputValue,
    setInputValue,
    isTyping,
    status,
    messagesEndRef,
    handleSend,
    handleKeyDown,
  };
}
