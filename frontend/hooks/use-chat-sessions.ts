"use client";

import { useState, useEffect, useCallback } from "react";
import { ChatSession } from "@/types/ai-chat";
import { fetchChatSessions } from "@/lib/api";

export const CHAT_SESSIONS_REFRESH_EVENT = "chat-sessions-refresh";

export function useChatSessions() {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const refreshSessions = useCallback(() => {
    fetchChatSessions()
      .then((data) => setSessions(data.sessions))
      .catch(() => setSessions([]));
  }, []);

  useEffect(() => {
    fetchChatSessions()
      .then((data) => setSessions(data.sessions))
      .catch(() => setSessions([]))
      .finally(() => setIsLoading(false));

    const interval = setInterval(refreshSessions, 30_000);

    const handleFocus = () => refreshSessions();
    window.addEventListener("focus", handleFocus);

    // Listen for refresh events from chat page
    const handleRefreshEvent = () => refreshSessions();
    window.addEventListener(CHAT_SESSIONS_REFRESH_EVENT, handleRefreshEvent);

    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", handleFocus);
      window.removeEventListener(CHAT_SESSIONS_REFRESH_EVENT, handleRefreshEvent);
    };
  }, [refreshSessions]);

  return { sessions, isLoading, refreshSessions };
}
